"""Expense and category business logic service for Finora."""

import csv
from datetime import date, timedelta
import io
import sqlite3
from typing import Any

from database import DatabaseManager
from models import Category, Transaction, format_money, to_cents
from services.exceptions import ConflictError, NotFoundError, ValidationError


_ALLOWED_SORT_MAP: dict[str, str] = {
    "date_desc": "t.transaction_date DESC, t.id DESC",
    "date_asc": "t.transaction_date ASC, t.id ASC",
    "amount_desc": "t.amount_cents DESC, t.transaction_date DESC",
    "amount_asc": "t.amount_cents ASC, t.transaction_date DESC",
    "description_asc": "LOWER(t.description) ASC, t.transaction_date DESC",
}


class ExpenseService:
    """Handles CRUD, filtering, validation, and CSV export for transactions and categories."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    def list_categories(self, category_type: str | None = None) -> list[Category]:
        """Return all categories, optionally filtered by 'income' or 'expense'."""
        if category_type:
            normalized = category_type.strip().lower()
            if normalized not in ("income", "expense"):
                raise ValidationError("Category type must be 'income' or 'expense'.")
            rows = self._db.fetch_all(
                """
                SELECT * FROM categories
                WHERE type = ?
                ORDER BY is_default DESC, LOWER(name) ASC
                """,
                (normalized,),
            )
        else:
            rows = self._db.fetch_all(
                """
                SELECT * FROM categories
                ORDER BY type ASC, is_default DESC, LOWER(name) ASC
                """
            )
        return [Category.from_row(row) for row in rows]

    def list_categories_with_counts(self) -> list[dict[str, Any]]:
        """Return categories along with their transaction counts and total amounts."""
        rows = self._db.fetch_all(
            """
            SELECT
                c.*,
                COUNT(t.id) AS transaction_count,
                COALESCE(SUM(t.amount_cents), 0) AS total_cents
            FROM categories c
            LEFT JOIN transactions t ON t.category_id = c.id
            GROUP BY c.id
            ORDER BY c.type ASC, c.is_default DESC, LOWER(c.name) ASC
            """
        )
        result: list[dict[str, Any]] = []
        for row in rows:
            cat = Category.from_row(row).to_dict()
            cat["transaction_count"] = int(row["transaction_count"])
            cat["total_cents"] = int(row["total_cents"])
            result.append(cat)
        return result

    def get_category(self, category_id: int) -> Category:
        """Fetch a single category by ID or raise NotFoundError."""
        row = self._db.fetch_one("SELECT * FROM categories WHERE id = ?", (category_id,))
        if row is None:
            raise NotFoundError(f"Category #{category_id} was not found.")
        return Category.from_row(row)

    def create_category(
        self,
        name: str,
        category_type: str,
        color: str = "#10B981",
        icon: str = "tag",
    ) -> Category:
        """Validate and persist a new category."""
        try:
            category = Category(name=name, type=category_type, color=color, icon=icon)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        try:
            new_id = self._db.execute_insert(
                """
                INSERT INTO categories (name, type, color, icon, is_default)
                VALUES (?, ?, ?, ?, 0)
                """,
                (category.name, category.type, category.color, category.icon),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                f"A {category.type} category named '{category.name}' already exists."
            ) from exc

        return self.get_category(new_id)

    def update_category(
        self,
        category_id: int,
        name: str,
        color: str,
        icon: str,
    ) -> Category:
        """Update a category's display name, color, and icon."""
        existing = self.get_category(category_id)
        try:
            updated = Category(
                id=existing.id,
                name=name,
                type=existing.type,
                color=color,
                icon=icon,
                is_default=existing.is_default,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        try:
            self._db.execute_modify(
                """
                UPDATE categories
                SET name = ?, color = ?, icon = ?
                WHERE id = ?
                """,
                (updated.name, updated.color, updated.icon, category_id),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                f"A {existing.type} category named '{updated.name}' already exists."
            ) from exc

        return self.get_category(category_id)

    def delete_category(self, category_id: int) -> None:
        """Delete a category if no transactions reference it."""
        self.get_category(category_id)
        try:
            self._db.execute_modify("DELETE FROM categories WHERE id = ?", (category_id,))
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                "Cannot delete this category because transactions are still using it. "
                "Reassign or delete those transactions first."
            ) from exc

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction with joined category metadata."""
        row = self._db.fetch_one(
            """
            SELECT
                t.*,
                c.name AS category_name,
                c.color AS category_color,
                c.icon AS category_icon
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.id = ?
            """,
            (transaction_id,),
        )
        if row is None:
            raise NotFoundError(f"Transaction #{transaction_id} was not found.")
        return Transaction.from_row(row)

    def _validate_category_matches_type(self, category_id: int, tx_type: str) -> Category:
        category = self.get_category(category_id)
        if category.type != tx_type:
            raise ValidationError(
                f"Category '{category.name}' is an {category.type} category, "
                f"not an {tx_type} category."
            )
        return category

    def create_transaction(
        self,
        *,
        category_id: int,
        tx_type: str,
        amount: Any,
        description: str,
        transaction_date: str,
        notes: str = "",
        payment_method: str = "card",
    ) -> Transaction:
        """Validate and create a new income or expense transaction."""
        try:
            amount_cents = to_cents(amount)
            tx = Transaction(
                category_id=int(category_id),
                type=tx_type,
                amount_cents=amount_cents,
                description=description,
                transaction_date=transaction_date,
                notes=notes,
                payment_method=payment_method,
            )
        except (ValueError, TypeError) as exc:
            raise ValidationError(str(exc)) from exc

        self._validate_category_matches_type(tx.category_id, tx.type)

        new_id = self._db.execute_insert(
            """
            INSERT INTO transactions
                (category_id, type, amount_cents, description, notes, transaction_date, payment_method)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tx.category_id,
                tx.type,
                tx.amount_cents,
                tx.description,
                tx.notes,
                tx.transaction_date,
                tx.payment_method,
            ),
        )
        return self.get_transaction(new_id)

    def update_transaction(
        self,
        transaction_id: int,
        *,
        category_id: int,
        tx_type: str,
        amount: Any,
        description: str,
        transaction_date: str,
        notes: str = "",
        payment_method: str = "card",
    ) -> Transaction:
        """Validate and update an existing transaction."""
        self.get_transaction(transaction_id)
        try:
            amount_cents = to_cents(amount)
            tx = Transaction(
                id=transaction_id,
                category_id=int(category_id),
                type=tx_type,
                amount_cents=amount_cents,
                description=description,
                transaction_date=transaction_date,
                notes=notes,
                payment_method=payment_method,
            )
        except (ValueError, TypeError) as exc:
            raise ValidationError(str(exc)) from exc

        self._validate_category_matches_type(tx.category_id, tx.type)

        self._db.execute_modify(
            """
            UPDATE transactions
            SET
                category_id = ?,
                type = ?,
                amount_cents = ?,
                description = ?,
                notes = ?,
                transaction_date = ?,
                payment_method = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                tx.category_id,
                tx.type,
                tx.amount_cents,
                tx.description,
                tx.notes,
                tx.transaction_date,
                tx.payment_method,
                transaction_id,
            ),
        )
        return self.get_transaction(transaction_id)

    def delete_transaction(self, transaction_id: int) -> None:
        """Delete a transaction by ID or raise NotFoundError."""
        affected = self._db.execute_modify(
            "DELETE FROM transactions WHERE id = ?",
            (transaction_id,),
        )
        if affected == 0:
            raise NotFoundError(f"Transaction #{transaction_id} was not found.")

    def list_transactions(
        self,
        *,
        search: str | None = None,
        tx_type: str | None = None,
        category_id: int | None = None,
        payment_method: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        sort: str = "date_desc",
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Transaction]:
        """Return transactions matching optional search and filter criteria."""
        clauses: list[str] = []
        params: list[Any] = []

        if search and search.strip():
            like_value = f"%{search.strip()}%"
            clauses.append("(t.description LIKE ? OR t.notes LIKE ? OR c.name LIKE ?)")
            params.extend([like_value, like_value, like_value])

        if tx_type and tx_type.strip().lower() in ("income", "expense"):
            clauses.append("t.type = ?")
            params.append(tx_type.strip().lower())

        if category_id:
            clauses.append("t.category_id = ?")
            params.append(int(category_id))

        if payment_method and payment_method.strip().lower():
            clauses.append("t.payment_method = ?")
            params.append(payment_method.strip().lower())

        if start_date and start_date.strip():
            clauses.append("t.transaction_date >= ?")
            params.append(start_date.strip())

        if end_date and end_date.strip():
            clauses.append("t.transaction_date <= ?")
            params.append(end_date.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order_sql = _ALLOWED_SORT_MAP.get(sort, _ALLOWED_SORT_MAP["date_desc"])

        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT ? OFFSET ?"
            params.extend([int(limit), max(0, int(offset))])

        rows = self._db.fetch_all(
            f"""
            SELECT
                t.*,
                c.name AS category_name,
                c.color AS category_color,
                c.icon AS category_icon
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            {where_sql}
            ORDER BY {order_sql}
            {limit_sql}
            """,
            params,
        )
        return [Transaction.from_row(row) for row in rows]

    def export_transactions_csv(
        self,
        *,
        symbol: str = "$",
        search: str | None = None,
        tx_type: str | None = None,
        category_id: int | None = None,
        payment_method: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> str:
        """Generate a RFC-4180 CSV string of filtered transactions."""
        transactions = self.list_transactions(
            search=search,
            tx_type=tx_type,
            category_id=category_id,
            payment_method=payment_method,
            start_date=start_date,
            end_date=end_date,
            sort="date_desc",
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "ID",
                "Date",
                "Type",
                "Category",
                "Description",
                "Payment Method",
                "Amount",
                "Notes",
            ]
        )
        for tx in transactions:
            writer.writerow(
                [
                    tx.id,
                    tx.transaction_date,
                    tx.type.title(),
                    tx.category_name or "",
                    tx.description,
                    tx.payment_method_label,
                    format_money(tx.signed_amount_cents, symbol=symbol, show_sign=True),
                    tx.notes,
                ]
            )
        return buffer.getvalue()

    def clear_all_transactions(self) -> int:
        """Remove all transactions (used only from explicit user action in Settings)."""
        return self._db.execute_modify("DELETE FROM transactions")

    def load_sample_data(self) -> dict[str, int]:
        """Insert a realistic multi-month sample dataset for exploration (user-triggered)."""
        existing = self._db.fetch_one("SELECT COUNT(*) AS count FROM transactions")["count"]
        if existing > 0:
            raise ConflictError(
                "Sample data can only be loaded when there are no existing transactions."
            )

        categories = {
            (row["name"], row["type"]): row["id"]
            for row in self._db.fetch_all("SELECT id, name, type FROM categories")
        }

        def cat_id(name: str, kind: str) -> int:
            return categories[(name, kind)]

        today = date.today()
        month_starts: list[date] = []
        y, m = today.year, today.month
        for _ in range(4):
            month_starts.append(date(y, m, 1))
            m -= 1
            if m == 0:
                m = 12
                y -= 1

        def safe_day(base: date, day_num: int) -> str:
            candidate = base + timedelta(days=day_num - 1)
            if candidate > today:
                return today.isoformat()
            return candidate.isoformat()

        tx_count = 0
        for idx, base in enumerate(month_starts):
            entries = [
                ("Salary", "income", "4800.00", "Monthly Salary Deposit", "bank_transfer", 1),
                ("Freelance", "income", f"{650 + idx * 120}.00", "UI Consulting Retainer", "bank_transfer", 14),
                ("Housing & Rent", "expense", "1450.00", "Apartment Monthly Rent", "bank_transfer", 2),
                ("Utilities & Bills", "expense", f"{142 + idx * 9}.50", "Electricity & Fiber Internet", "card", 5),
                ("Food & Dining", "expense", "86.40", "Whole Foods Groceries", "card", 4),
                ("Food & Dining", "expense", "54.20", "Weekend Sushi Dinner", "card", 9),
                ("Food & Dining", "expense", "19.85", "Morning Coffee & Pastry", "digital_wallet", 12),
                ("Food & Dining", "expense", "72.10", "Trader Joe's Weekly Shop", "card", 18),
                ("Transportation", "expense", "62.00", "Fuel Refill", "card", 7),
                ("Transportation", "expense", "34.50", "Metro Pass Top-Up", "digital_wallet", 15),
                ("Subscriptions", "expense", "15.99", "Streaming Plan", "card", 6),
                ("Subscriptions", "expense", "19.99", "Cloud Storage & Productivity", "card", 11),
                ("Health & Wellness", "expense", "49.00", "Gym Membership", "card", 3),
                ("Shopping", "expense", f"{118 + idx * 25}.00", "Seasonal Wardrobe Essentials", "card", 16),
                ("Entertainment", "expense", "42.00", "Cinema & Snacks", "digital_wallet", 20),
            ]
            if idx == 0:
                entries.append(
                    ("Investments", "income", "215.00", "Quarterly Dividend Payout", "bank_transfer", min(today.day, 21))
                )
            for name, kind, amount, desc, method, day_num in entries:
                if (name, kind) in categories:
                    self.create_transaction(
                        category_id=cat_id(name, kind),
                        tx_type=kind,
                        amount=amount,
                        description=desc,
                        transaction_date=safe_day(base, day_num),
                        payment_method=method,
                    )
                    tx_count += 1

        # Seed realistic current-month budgets
        budget_specs = [
            ("Food & Dining", 45000),
            ("Housing & Rent", 150000),
            ("Transportation", 18000),
            ("Utilities & Bills", 20000),
            ("Shopping", 22000),
            ("Entertainment", 12000),
            ("Health & Wellness", 8000),
            ("Subscriptions", 6000),
        ]
        budget_count = 0
        for name, limit_cents in budget_specs:
            if (name, "expense") in categories:
                self._db.execute_insert(
                    """
                    INSERT OR IGNORE INTO budgets (category_id, year, month, limit_cents)
                    VALUES (?, ?, ?, ?)
                    """,
                    (cat_id(name, "expense"), today.year, today.month, limit_cents),
                )
                budget_count += 1

        return {"transactions": tx_count, "budgets": budget_count}
