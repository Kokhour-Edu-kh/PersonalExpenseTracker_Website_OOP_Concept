"""Application settings service for Finora."""

from typing import Any

from database import DatabaseManager
from models import Setting
from services.exceptions import ValidationError

CURRENCY_CATALOG: dict[str, tuple[str, str]] = {
    "USD": ("$", "US Dollar (USD)"),
    "EUR": ("€", "Euro (EUR)"),
    "GBP": ("£", "British Pound (GBP)"),
    "JPY": ("¥", "Japanese Yen (JPY)"),
    "CAD": ("$", "Canadian Dollar (CAD)"),
    "AUD": ("$", "Australian Dollar (AUD)"),
    "SGD": ("$", "Singapore Dollar (SGD)"),
    "KHR": ("៛", "Cambodian Riel (KHR)"),
    "THB": ("฿", "Thai Baht (THB)"),
    "INR": ("₹", "Indian Rupee (INR)"),
}

VALID_DATE_FORMATS = frozenset({"YYYY-MM-DD", "MMM DD, YYYY", "DD/MM/YYYY", "MM/DD/YYYY"})
VALID_THEMES = frozenset({"light", "dark"})


class SettingsService:
    """Reads, validates, and persists user preferences in SQLite."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get_all(self) -> dict[str, str]:
        """Return all settings as a simple key -> value dictionary."""
        rows = self._db.fetch_all("SELECT * FROM settings ORDER BY key ASC")
        return {Setting.from_row(row).key: Setting.from_row(row).value for row in rows}

    def get(self, key: str, default: str = "") -> str:
        """Return a single setting value or a fallback default."""
        row = self._db.fetch_one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def get_currency_symbol(self) -> str:
        return self.get("currency_symbol", "$")

    def get_budget_alert_pct(self) -> int:
        raw = self.get("monthly_budget_alert_pct", "80")
        try:
            pct = int(raw)
        except ValueError:
            return 80
        return max(10, min(100, pct))

    def _upsert(self, key: str, value: str) -> None:
        self._db.execute_modify(
            """
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = datetime('now')
            """,
            (key, value),
        )

    def update_preferences(self, payload: dict[str, Any]) -> dict[str, str]:
        """Validate and save user-editable application preferences."""
        if "currency" in payload:
            code = str(payload["currency"]).strip().upper()
            if code not in CURRENCY_CATALOG:
                raise ValidationError(f"Unsupported currency code: {code}.")
            symbol, _ = CURRENCY_CATALOG[code]
            self._upsert("currency", code)
            self._upsert("currency_symbol", symbol)

        if "date_format" in payload:
            fmt = str(payload["date_format"]).strip()
            if fmt not in VALID_DATE_FORMATS:
                raise ValidationError("Invalid date format selection.")
            self._upsert("date_format", fmt)

        if "theme" in payload:
            theme = str(payload["theme"]).strip().lower()
            if theme not in VALID_THEMES:
                raise ValidationError("Theme must be 'light' or 'dark'.")
            self._upsert("theme", theme)

        if "monthly_budget_alert_pct" in payload:
            try:
                pct = int(payload["monthly_budget_alert_pct"])
            except (ValueError, TypeError) as exc:
                raise ValidationError("Budget alert threshold must be a whole number.") from exc
            if not (10 <= pct <= 100):
                raise ValidationError("Budget alert threshold must be between 10% and 100%.")
            self._upsert("monthly_budget_alert_pct", str(pct))

        return self.get_all()
