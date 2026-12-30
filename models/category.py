"""Category domain model for Finora."""

import re
import sqlite3
from typing import Any

VALID_CATEGORY_TYPES = frozenset({"income", "expense"})
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class Category:
    """Represents an income or expense classification category."""

    def __init__(
        self,
        name: str,
        type: str,
        color: str = "#10B981",
        icon: str = "tag",
        is_default: bool = False,
        id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        self.id = id
        self.name = name
        self.type = type
        self.color = color
        self.icon = icon
        self.is_default = bool(is_default)
        self.created_at = created_at

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Category name cannot be empty.")
        if len(cleaned) > 50:
            raise ValueError("Category name must be 50 characters or fewer.")
        self._name = cleaned

    @property
    def type(self) -> str:
        return self._type

    @type.setter
    def type(self, value: str) -> None:
        normalized = (value or "").strip().lower()
        if normalized not in VALID_CATEGORY_TYPES:
            raise ValueError("Category type must be 'income' or 'expense'.")
        self._type = normalized

    @property
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, value: str) -> None:
        cleaned = (value or "").strip()
        if not HEX_COLOR_RE.match(cleaned):
            raise ValueError("Category color must be a valid hex code (e.g., #10B981).")
        self._color = cleaned.upper()

    @property
    def icon(self) -> str:
        return self._icon

    @icon.setter
    def icon(self, value: str) -> None:
        cleaned = (value or "tag").strip().lower()
        if len(cleaned) > 40:
            raise ValueError("Category icon name is too long.")
        self._icon = cleaned or "tag"

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Category":
        """Build a Category instance from a SQLite row."""
        return cls(
            id=row["id"],
            name=row["name"],
            type=row["type"],
            color=row["color"],
            icon=row["icon"],
            is_default=bool(row["is_default"]),
            created_at=row["created_at"],
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the Category to a JSON-friendly dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "color": self.color,
            "icon": self.icon,
            "is_default": self.is_default,
            "created_at": self.created_at,
        }

    def __repr__(self) -> str:
        return f"Category(id={self.id!r}, name={self.name!r}, type={self.type!r})"
