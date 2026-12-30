"""Database management module for Finora.

Encapsulates all SQLite connection setup, schema initialization, default seeding,
and safe parameterized query execution inside the DatabaseManager class.
"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Sequence


# Path to the SQL schema file sitting right next to this module
SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


# Default categories seeded idempotently on first startup
DEFAULT_CATEGORIES: tuple[tuple[str, str, str, str], ...] = (
    # Expense categories: (name, type, color, icon)
    ("Food & Dining", "expense", "#F97316", "utensils"),
    ("Housing & Rent", "expense", "#6366F1", "home"),
    ("Transportation", "expense", "#0EA5E9", "car"),
    ("Utilities & Bills", "expense", "#EAB308", "zap"),
    ("Shopping", "expense", "#EC4899", "shopping-bag"),
    ("Health & Wellness", "expense", "#14B8A6", "heart-pulse"),
    ("Entertainment", "expense", "#8B5CF6", "film"),
    ("Education", "expense", "#3B82F6", "graduation-cap"),
    ("Subscriptions", "expense", "#F43F5E", "repeat"),
    ("Other Expense", "expense", "#64748B", "ellipsis"),
    # Income categories: (name, type, color, icon)
    ("Salary", "income", "#10B981", "briefcase"),
    ("Freelance", "income", "#06B6D4", "laptop"),
    ("Investments", "income", "#22C55E", "trending-up"),
    ("Gift & Bonus", "income", "#84CC16", "gift"),
    ("Other Income", "income", "#64748B", "plus-circle"),
)

# Default application settings seeded idempotently on first startup
DEFAULT_SETTINGS: tuple[tuple[str, str], ...] = (
    ("currency", "USD"),
    ("currency_symbol", "$"),
    ("date_format", "YYYY-MM-DD"),
    ("theme", "light"),
    ("monthly_budget_alert_pct", "80"),
    ("app_name", "Finora"),
)


class DatabaseManager:
    """Manages SQLite connections, schema creation, and parameterized queries."""

    def __init__(self, db_path: Path | str) -> None:
        """Create a DatabaseManager targeting a file path or ':memory:'.

        Args:
            db_path: Path to the SQLite database file, or ':memory:' for tests.
        """
        self._is_memory = str(db_path) == ":memory:"
        self._db_path = ":memory:" if self._is_memory else str(Path(db_path))
        # In-memory SQLite databases disappear when their connection closes,
        # so we keep a single persistent connection for ':memory:' mode.
        self._memory_conn: sqlite3.Connection | None = None

        if not self._is_memory:
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)

    @property
    def db_path(self) -> str:
        """Return the configured SQLite database path."""
        return self._db_path

    def _configure_connection(self, conn: sqlite3.Connection) -> sqlite3.Connection:
        """Apply consistent SQLite settings to every connection."""
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if not self._is_memory:
            # WAL improves concurrency and crash safety for local SQLite files
            conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _acquire_connection(self) -> tuple[sqlite3.Connection, bool]:
        """Return (connection, should_close) for the current database mode."""
        if self._is_memory:
            if self._memory_conn is None:
                self._memory_conn = self._configure_connection(sqlite3.connect(":memory:"))
            return self._memory_conn, False

        conn = self._configure_connection(sqlite3.connect(self._db_path))
        return conn, True

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Provide a transactional SQLite connection context manager.

        Automatically commits on success and rolls back if an exception occurs.
        """
        conn, should_close = self._acquire_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if should_close:
                conn.close()

    def initialize_database(self, seed_defaults: bool = True) -> None:
        """Create tables/indexes from schema.sql and optionally seed default rows."""
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        with self.connection() as conn:
            conn.executescript(schema_sql)
            # executescript resets implicit transaction state, so re-enable FK pragma
            conn.execute("PRAGMA foreign_keys = ON;")

        if seed_defaults:
            self.seed_defaults()

    def seed_defaults(self) -> None:
        """Insert default categories and settings without duplicating existing rows."""
        with self.connection() as conn:
            conn.executemany(
                """
                INSERT OR IGNORE INTO categories (name, type, color, icon, is_default)
                VALUES (?, ?, ?, ?, 1)
                """,
                DEFAULT_CATEGORIES,
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO settings (key, value)
                VALUES (?, ?)
                """,
                DEFAULT_SETTINGS,
            )

    def fetch_one(
        self, query: str, params: Sequence[Any] = ()
    ) -> sqlite3.Row | None:
        """Execute a parameterized SELECT query and return a single row or None."""
        with self.connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return cursor.fetchone()

    def fetch_all(
        self, query: str, params: Sequence[Any] = ()
    ) -> list[sqlite3.Row]:
        """Execute a parameterized SELECT query and return all matching rows."""
        with self.connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return cursor.fetchall()

    def execute_insert(self, query: str, params: Sequence[Any] = ()) -> int:
        """Execute a parameterized INSERT query and return the new row's ID."""
        with self.connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return int(cursor.lastrowid)

    def execute_modify(self, query: str, params: Sequence[Any] = ()) -> int:
        """Execute a parameterized UPDATE or DELETE query and return affected row count."""
        with self.connection() as conn:
            cursor = conn.execute(query, tuple(params))
            return cursor.rowcount

    def close(self) -> None:
        """Close the persistent in-memory connection, if one is open."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None
