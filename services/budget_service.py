"""Budget business logic service for Finora."""

import sqlite3
from typing import Any

from database import DatabaseManager
from models import Budget, format_money, to_cents
from services.exceptions import ConflictError, NotFoundError, ValidationError


class BudgetService:
    """Manages monthly category budgets and real-time spending utilization."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def _validate_period(self, year: int, month: int) -> tuple[int, int]:
        try:
            y = int(year)
            m = int(month)
        except (ValueError, TypeError) as exc:
            raise ValidationError("Year and month must be valid integers.") from exc
        if not (2000 <= y <= 2100):
            raise ValidationError("Year must be between 2000 and 2100.")
        if not (1 <= m <= 12):
            raise ValidationError("Month must be between 1 and 12.")
        return y, m

    def _month_prefix(self, year: int, month: int) -> str:
        return f"{year:04d}-{month:02d}-%"

    def list_budgets(self, year: int, month: int) -> list[Budget]:
        """Return all budgets for a given month with live spent_cents calculated from transactions."""
        y, m = self._validate_period(year, month)
        prefix = self._month_prefix(y, m)

        rows = self._db.fetch_all(
            """
            SELECT
                b.*,
                c.name AS category_name,
                c.color AS category_color,
                c.icon AS category_icon,
                COALESCE(
                    (
                        SELECT SUM(t.amount_cents)
                        FROM transactions t
                        WHERE t.category_id = b.category_id
                          AND t.type = 'expense'
                          AND t.transaction_date LIKE ?
                    ),
                    0
                ) AS spent_cents
            FROM budgets b
            JOIN categories c ON c.id = b.category_id
            WHERE b.year = ? AND b.month = ?
            ORDER BY LOWER(c.name) ASC
            """,
            (prefix, y, m),
        )
        return [Budget.from_row(row) for row in rows]

    def get_budget(self, budget_id: int) -> Budget:
        """Fetch a single budget by ID with live spent_cents."""
        base = self._db.fetch_one("SELECT year, month FROM budgets WHERE id = ?", (budget_id,))
        if base is None:
            raise NotFoundError(f"Budget #{budget_id} was not found.")
        prefix = self._month_prefix(base["year"], base["month"])
        row = self._db.fetch_one(
            """
            SELECT
                b.*,
                c.name AS category_name,
                c.color AS category_color,
                c.icon AS category_icon,
                COALESCE(
                    (
                        SELECT SUM(t.amount_cents)
                        FROM transactions t
                        WHERE t.category_id = b.category_id
                          AND t.type = 'expense'
                          AND t.transaction_date LIKE ?
                    ),
                    0
                ) AS spent_cents
            FROM budgets b
            JOIN categories c ON c.id = b.category_id
            WHERE b.id = ?
            """,
            (prefix, budget_id),
        )
        return Budget.from_row(row)

    def create_or_update_budget(
        self,
        *,
        category_id: int,
        year: int,
        month: int,
        limit_amount: Any,
    ) -> Budget:
        """Create a monthly budget or update its limit if one already exists for the period."""
        y, m = self._validate_period(year, month)
        try:
            limit_cents = to_cents(limit_amount)
            cat_id = int(category_id)
        except (ValueError, TypeError) as exc:
            raise ValidationError(str(exc)) from exc

        cat = self._db.fetch_one("SELECT id, name, type FROM categories WHERE id = ?", (cat_id,))
        if cat is None:
            raise NotFoundError(f"Category #{cat_id} was not found.")
        if cat["type"] != "expense":
            raise ValidationError(
                f"Budgets can only be set for expense categories ('{cat['name']}' is income)."
            )

        existing = self._db.fetch_one(
            "SELECT id FROM budgets WHERE category_id = ? AND year = ? AND month = ?",
            (cat_id, y, m),
        )
        if existing:
            self._db.execute_modify(
                """
                UPDATE budgets
                SET limit_cents = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (limit_cents, existing["id"]),
            )
            return self.get_budget(existing["id"])

        try:
            new_id = self._db.execute_insert(
                """
                INSERT INTO budgets (category_id, year, month, limit_cents)
                VALUES (?, ?, ?, ?)
                """,
                (cat_id, y, m, limit_cents),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError("A budget already exists for that category and month.") from exc

        return self.get_budget(new_id)

    def delete_budget(self, budget_id: int) -> None:
        """Delete a budget entry."""
        affected = self._db.execute_modify("DELETE FROM budgets WHERE id = ?", (budget_id,))
        if affected == 0:
            raise NotFoundError(f"Budget #{budget_id} was not found.")

    def get_budget_summary(
        self,
        year: int,
        month: int,
        *,
        symbol: str = "$",
        alert_pct: int = 80,
    ) -> dict[str, Any]:
        """Compute aggregate budget health statistics for a month."""
        budgets = self.list_budgets(year, month)
        total_limit = sum(b.limit_cents for b in budgets)
        total_spent = sum(b.spent_cents for b in budgets)
        remaining = total_limit - total_spent
        overall_pct = round((total_spent / total_limit) * 100, 1) if total_limit > 0 else 0.0
        warning_count = sum(1 for b in budgets if b.get_status(alert_pct) == "warning")
        exceeded_count = sum(1 for b in budgets if b.is_over_budget)

        return {
            "year": year,
            "month": month,
            "count": len(budgets),
            "total_limit_cents": total_limit,
            "formatted_total_limit": format_money(total_limit, symbol=symbol),
            "total_spent_cents": total_spent,
            "formatted_total_spent": format_money(total_spent, symbol=symbol),
            "remaining_cents": remaining,
            "formatted_remaining": format_money(remaining, symbol=symbol),
            "overall_pct": overall_pct,
            "progress_bar_pct": min(100.0, overall_pct),
            "warning_count": warning_count,
            "exceeded_count": exceeded_count,
            "items": [b.to_dict(symbol=symbol, alert_pct=alert_pct) for b in budgets],
        }
