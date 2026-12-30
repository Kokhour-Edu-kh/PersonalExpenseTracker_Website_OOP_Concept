"""Transaction domain model for Finora."""

from datetime import date
from decimal import Decimal
import sqlite3
from typing import Any

from models.money import cents_to_decimal, format_money

VALID_TRANSACTION_TYPES = frozenset({"income", "expense"})
VALID_PAYMENT_METHODS = frozenset(
    {"cash", "card", "bank_transfer", "digital_wallet", "other"}
)

PAYMENT_METHOD_LABELS: dict[str, str] = {
    "cash": "Cash",
    "card": "Card",
    "bank_transfer": "Bank Transfer",
    "digital_wallet": "Digital Wallet",
    "other": "Other",
}


class Transaction:
    """Represents a single income or expense financial transaction."""

    def __init__(
        self,
        category_id: int,
        type: str,
        amount_cents: int,
        description: str,
        transaction_date: str,
        notes: str = "",
        payment_method: str = "card",
        id: int | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
        category_name: str | None = None,
        category_color: str | None = None,
        category_icon: str | None = None,
    ) -> None:
        self.id = id
        self.category_id = category_id
        self.type = type
        self.amount_cents = amount_cents
        self.description = description
        self.notes = (notes or "").strip()
        self.transaction_date = transaction_date
        self.payment_method = payment_method
        self.created_at = created_at
        self.updated_at = updated_at
        # Optional metadata populated when queries JOIN categories
        self.category_name = category_name
        self.category_color = category_color
        self.category_icon = category_icon

    @property
    def category_id(self) -> int:
        return self._category_id

    @category_id.setter
    def category_id(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("category_id must be a positive integer.")
        self._category_id = value

    @property
    def type(self) -> str:
        return self._type

    @type.setter
    def type(self, value: str) -> None:
        normalized = (value or "").strip().lower()
        if normalized not in VALID_TRANSACTION_TYPES:
            raise ValueError("Transaction type must be 'income' or 'expense'.")
        self._type = normalized

    @property
    def amount_cents(self) -> int:
        return self._amount_cents

    @amount_cents.setter
    def amount_cents(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("amount_cents must be a positive integer.")
        self._amount_cents = value

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Description cannot be empty.")
        if len(cleaned) > 120:
            raise ValueError("Description must be 120 characters or fewer.")
        self._description = cleaned

    @property
    def transaction_date(self) -> str:
        return self._transaction_date

    @transaction_date.setter
    def transaction_date(self, value: str) -> None:
        cleaned = (value or "").strip()
        try:
            # Validates both YYYY-MM-DD shape AND real calendar dates (rejects 2026-02-30)
            parsed = date.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError("transaction_date must be a valid YYYY-MM-DD date.") from exc
        self._transaction_date = parsed.isoformat()

    @property
    def payment_method(self) -> str:
        return self._payment_method

    @payment_method.setter
    def payment_method(self, value: str) -> None:
        normalized = (value or "card").strip().lower()
        if normalized not in VALID_PAYMENT_METHODS:
            raise ValueError(
                f"Invalid payment method: {value!r}. Must be one of {sorted(VALID_PAYMENT_METHODS)}."
            )
        self._payment_method = normalized

    @property
    def amount(self) -> Decimal:
        """Return the transaction amount as a Decimal (e.g., Decimal('18.50'))."""
        return cents_to_decimal(self._amount_cents)

    @property
    def signed_amount_cents(self) -> int:
        """Return positive cents for income and negative cents for expenses."""
        return self._amount_cents if self._type == "income" else -self._amount_cents

    @property
    def payment_method_label(self) -> str:
        """Return a human-friendly label for the payment method."""
        return PAYMENT_METHOD_LABELS.get(self._payment_method, self._payment_method.title())

    def format_amount(self, symbol: str = "$", *, show_sign: bool = False) -> str:
        """Format this transaction's amount with currency symbol."""
        raw = self.signed_amount_cents if show_sign else self._amount_cents
        return format_money(raw, symbol=symbol, show_sign=show_sign)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Transaction":
        """Build a Transaction instance from a SQLite row (supports joined category columns)."""
        keys = row.keys()
        return cls(
            id=row["id"],
            category_id=row["category_id"],
            type=row["type"],
            amount_cents=row["amount_cents"],
            description=row["description"],
            notes=row["notes"],
            transaction_date=row["transaction_date"],
            payment_method=row["payment_method"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            category_name=row["category_name"] if "category_name" in keys else None,
            category_color=row["category_color"] if "category_color" in keys else None,
            category_icon=row["category_icon"] if "category_icon" in keys else None,
        )

    def to_dict(self, symbol: str = "$") -> dict[str, Any]:
        """Serialize the Transaction to a JSON-friendly dictionary."""
        return {
            "id": self.id,
            "category_id": self.category_id,
            "category_name": self.category_name,
            "category_color": self.category_color,
            "category_icon": self.category_icon,
            "type": self.type,
            "amount_cents": self.amount_cents,
            "signed_amount_cents": self.signed_amount_cents,
            "amount": float(self.amount),
            "formatted_amount": self.format_amount(symbol=symbol, show_sign=True),
            "description": self.description,
            "notes": self.notes,
            "transaction_date": self.transaction_date,
            "payment_method": self.payment_method,
            "payment_method_label": self.payment_method_label,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def __repr__(self) -> str:
        return (
            f"Transaction(id={self.id!r}, type={self.type!r}, "
            f"amount_cents={self.amount_cents!r}, date={self.transaction_date!r})"
        )
