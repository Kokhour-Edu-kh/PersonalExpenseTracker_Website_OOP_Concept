"""Budget domain model for Finora."""

import calendar
from decimal import Decimal
import sqlite3
from typing import Any

from models.money import cents_to_decimal, format_money


class Budget:
    """Represents a monthly spending limit for a single expense category."""

    def __init__(
        self,
        category_id: int,
        year: int,
        month: int,
        limit_cents: int,
        id: int | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
        category_name: str | None = None,
        category_color: str | None = None,
        category_icon: str | None = None,
        spent_cents: int = 0,
    ) -> None:
        self.id = id
        self.category_id = category_id
        self.year = year
        self.month = month
        self.limit_cents = limit_cents
        self.created_at = created_at
        self.updated_at = updated_at
        self.category_name = category_name
        self.category_color = category_color
        self.category_icon = category_icon
        self.spent_cents = max(0, int(spent_cents or 0))

    @property
    def category_id(self) -> int:
        return self._category_id

    @category_id.setter
    def category_id(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("category_id must be a positive integer.")
        self._category_id = value

    @property
    def year(self) -> int:
        return self._year

    @year.setter
    def year(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or not (2000 <= value <= 2100):
            raise ValueError("year must be an integer between 2000 and 2100.")
        self._year = value

    @property
    def month(self) -> int:
        return self._month

    @month.setter
    def month(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or not (1 <= value <= 12):
            raise ValueError("month must be an integer between 1 and 12.")
        self._month = value

    @property
    def limit_cents(self) -> int:
        return self._limit_cents

    @limit_cents.setter
    def limit_cents(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("limit_cents must be a positive integer.")
        self._limit_cents = value

    @property
    def limit_amount(self) -> Decimal:
        return cents_to_decimal(self._limit_cents)

    @property
    def spent_amount(self) -> Decimal:
        return cents_to_decimal(self.spent_cents)

    @property
    def remaining_cents(self) -> int:
        """Return remaining budget in cents (negative if over budget)."""
        return self._limit_cents - self.spent_cents

    @property
    def utilization_pct(self) -> float:
        """Return percentage of budget used (rounded to 1 decimal place)."""
        return round((self.spent_cents / self._limit_cents) * 100, 1)

    @property
    def progress_bar_pct(self) -> float:
        """Return utilization capped at 100.0% for UI progress bars."""
        return min(100.0, self.utilization_pct)

    @property
    def is_over_budget(self) -> bool:
        return self.spent_cents > self._limit_cents

    @property
    def period_label(self) -> str:
        """Return formatted label such as 'December 2026'."""
        return f"{calendar.month_name[self._month]} {self._year}"

    def get_status(self, alert_pct: int = 80) -> str:
        """Classify budget health as 'healthy', 'warning', or 'exceeded'."""
        if self.is_over_budget:
            return "exceeded"
        if self.utilization_pct >= alert_pct:
            return "warning"
        return "healthy"

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Budget":
        """Build a Budget instance from a SQLite row (supports joined columns)."""
        keys = row.keys()
        return cls(
            id=row["id"],
            category_id=row["category_id"],
            year=row["year"],
            month=row["month"],
            limit_cents=row["limit_cents"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            category_name=row["category_name"] if "category_name" in keys else None,
            category_color=row["category_color"] if "category_color" in keys else None,
            category_icon=row["category_icon"] if "category_icon" in keys else None,
            spent_cents=row["spent_cents"] if "spent_cents" in keys else 0,
        )

    def to_dict(self, symbol: str = "$", alert_pct: int = 80) -> dict[str, Any]:
        """Serialize the Budget with live progress metrics."""
        return {
            "id": self.id,
            "category_id": self.category_id,
            "category_name": self.category_name,
            "category_color": self.category_color,
            "category_icon": self.category_icon,
            "year": self.year,
            "month": self.month,
            "period_label": self.period_label,
            "limit_cents": self.limit_cents,
            "limit_amount": float(self.limit_amount),
            "formatted_limit": format_money(self.limit_cents, symbol=symbol),
            "spent_cents": self.spent_cents,
            "spent_amount": float(self.spent_amount),
            "formatted_spent": format_money(self.spent_cents, symbol=symbol),
            "remaining_cents": self.remaining_cents,
            "formatted_remaining": format_money(self.remaining_cents, symbol=symbol),
            "utilization_pct": self.utilization_pct,
            "progress_bar_pct": self.progress_bar_pct,
            "is_over_budget": self.is_over_budget,
            "status": self.get_status(alert_pct),
        }

    def __repr__(self) -> str:
        return (
            f"Budget(id={self.id!r}, category_id={self.category_id!r}, "
            f"period={self.year}-{self.month:02d}, limit_cents={self.limit_cents!r})"
        )
