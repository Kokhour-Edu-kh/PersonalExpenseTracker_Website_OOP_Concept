"""Stage 2 verification tests: SQLite schema, constraints, persistence, and DatabaseManager."""

from pathlib import Path
import sqlite3
import pytest

from app import create_app
from config import TestingConfig
from database import DEFAULT_CATEGORIES, DEFAULT_SETTINGS, DatabaseManager


@pytest.fixture
def db() -> DatabaseManager:
    """Provide a fresh, initialized in-memory DatabaseManager for each test."""
    manager = DatabaseManager(":memory:")
    manager.initialize_database()
    yield manager
    manager.close()


def test_tables_and_indexes_created(db: DatabaseManager):
    table_rows = db.fetch_all(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )
    table_names = {row["name"] for row in table_rows}
    assert table_names == {"categories", "transactions", "budgets", "settings"}

    index_rows = db.fetch_all(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'idx_%'"
    )
    index_names = {row["name"] for row in index_rows}
    assert {
        "idx_transactions_date",
        "idx_transactions_category",
        "idx_transactions_type_date",
        "idx_budgets_year_month",
    }.issubset(index_names)


def test_seed_defaults_are_idempotent(db: DatabaseManager):
    # Calling initialize_database a second time must not duplicate defaults
    db.initialize_database()

    cat_count = db.fetch_one("SELECT COUNT(*) AS count FROM categories")["count"]
    setting_count = db.fetch_one("SELECT COUNT(*) AS count FROM settings")["count"]

    assert cat_count == len(DEFAULT_CATEGORIES)
    assert setting_count == len(DEFAULT_SETTINGS)


def test_insert_and_query_transaction_with_integer_cents(db: DatabaseManager):
    food = db.fetch_one(
        "SELECT id FROM categories WHERE name = ? AND type = ?",
        ("Food & Dining", "expense"),
    )
    assert food is not None

    tx_id = db.execute_insert(
        """
        INSERT INTO transactions
            (category_id, type, amount_cents, description, notes, transaction_date, payment_method)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (food["id"], "expense", 1850, "Lunch bowl", "Team lunch", "2026-12-30", "card"),
    )
    assert tx_id == 1

    saved = db.fetch_one("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    assert saved is not None
    assert saved["amount_cents"] == 1850
    assert isinstance(saved["amount_cents"], int)
    assert saved["description"] == "Lunch bowl"


def test_check_constraints_reject_invalid_data(db: DatabaseManager):
    food = db.fetch_one(
        "SELECT id FROM categories WHERE name = ? AND type = ?",
        ("Food & Dining", "expense"),
    )

    # Zero or negative amount must fail
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
            VALUES (?, 'expense', 0, 'Invalid zero', '2026-12-30')
            """,
            (food["id"],),
        )

    # Invalid transaction type must fail
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
            VALUES (?, 'transfer', 1000, 'Invalid type', '2026-12-30')
            """,
            (food["id"],),
        )

    # Invalid date format must fail
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
            VALUES (?, 'expense', 1000, 'Bad date', '30-12-2026')
            """,
            (food["id"],),
        )

    # Invalid budget month (13) must fail
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO budgets (category_id, year, month, limit_cents)
            VALUES (?, 2026, 13, 50000)
            """,
            (food["id"],),
        )


def test_foreign_key_and_unique_constraints(db: DatabaseManager):
    # Non-existent category_id must fail due to PRAGMA foreign_keys = ON
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
            VALUES (99999, 'expense', 500, 'Orphan tx', '2026-12-30')
            """
        )

    # Duplicate category (name, type) must fail
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            "INSERT INTO categories (name, type) VALUES (?, ?)",
            ("Food & Dining", "expense"),
        )

    # Duplicate budget (category_id, year, month) must fail
    food_id = db.fetch_one("SELECT id FROM categories WHERE name = 'Food & Dining'")["id"]
    db.execute_insert(
        "INSERT INTO budgets (category_id, year, month, limit_cents) VALUES (?, 2026, 12, 45000)",
        (food_id,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            "INSERT INTO budgets (category_id, year, month, limit_cents) VALUES (?, 2026, 12, 60000)",
            (food_id,),
        )


def test_on_delete_restrict_protects_used_categories(db: DatabaseManager):
    custom_cat_id = db.execute_insert(
        "INSERT INTO categories (name, type) VALUES (?, ?)",
        ("Hobbies", "expense"),
    )
    db.execute_insert(
        """
        INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
        VALUES (?, 'expense', 2500, 'Model kit', '2026-12-30')
        """,
        (custom_cat_id,),
    )

    # Deleting a category with existing transactions must be blocked
    with pytest.raises(sqlite3.IntegrityError):
        db.execute_modify("DELETE FROM categories WHERE id = ?", (custom_cat_id,))


def test_on_delete_cascade_removes_budgets_for_unused_category(db: DatabaseManager):
    temp_cat_id = db.execute_insert(
        "INSERT INTO categories (name, type) VALUES (?, ?)",
        ("Temp Category", "expense"),
    )
    db.execute_insert(
        "INSERT INTO budgets (category_id, year, month, limit_cents) VALUES (?, 2026, 12, 10000)",
        (temp_cat_id,),
    )

    deleted = db.execute_modify("DELETE FROM categories WHERE id = ?", (temp_cat_id,))
    assert deleted == 1
    assert db.fetch_all("SELECT * FROM budgets WHERE category_id = ?", (temp_cat_id,)) == []


def test_parameterized_queries_block_sql_injection(db: DatabaseManager):
    malicious_input = "' OR '1'='1"
    rows = db.fetch_all(
        "SELECT * FROM categories WHERE name = ?",
        (malicious_input,),
    )
    assert rows == []


def test_file_database_persists_across_restarts(tmp_path: Path):
    db_file = tmp_path / "finora_persist.db"

    # First session: initialize DB and save a transaction
    first_session = DatabaseManager(db_file)
    first_session.initialize_database()
    salary_id = first_session.fetch_one(
        "SELECT id FROM categories WHERE name = ? AND type = ?",
        ("Salary", "income"),
    )["id"]
    first_session.execute_insert(
        """
        INSERT INTO transactions (category_id, type, amount_cents, description, transaction_date)
        VALUES (?, 'income', 350000, 'December payroll', '2026-12-28')
        """,
        (salary_id,),
    )
    del first_session

    # Second session: reopen the same file (simulates restarting the Flask app)
    second_session = DatabaseManager(db_file)
    row = second_session.fetch_one(
        "SELECT description, amount_cents FROM transactions WHERE description = ?",
        ("December payroll",),
    )
    assert row is not None
    assert row["description"] == "December payroll"
    assert row["amount_cents"] == 350000


def test_app_factory_initializes_database_extension():
    app = create_app(TestingConfig)
    db_manager = app.extensions.get("db")
    assert isinstance(db_manager, DatabaseManager)

    count = db_manager.fetch_one("SELECT COUNT(*) AS count FROM categories")["count"]
    assert count == len(DEFAULT_CATEGORIES)
    db_manager.close()
