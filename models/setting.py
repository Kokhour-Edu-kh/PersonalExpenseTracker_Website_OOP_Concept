"""Setting domain model for Finora."""

import sqlite3
from typing import Any


class Setting:
    """Represents a key-value application preference."""

    def __init__(
        self,
        key: str,
        value: str,
        updated_at: str | None = None,
    ) -> None:
        cleaned_key = (key or "").strip()
        if not cleaned_key:
            raise ValueError("Setting key cannot be empty.")
        self.key = cleaned_key
        self.value = "" if value is None else str(value)
        self.updated_at = updated_at

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Setting":
        """Build a Setting instance from a SQLite row."""
        return cls(
            key=row["key"],
            value=row["value"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "updated_at": self.updated_at,
        }

    def __repr__(self) -> str:
        return f"Setting(key={self.key!r}, value={self.value!r})"
