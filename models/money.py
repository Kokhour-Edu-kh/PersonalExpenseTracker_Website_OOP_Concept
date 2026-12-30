"""Safe monetary conversion and formatting helpers for Finora.

All money is stored internally as integer minor units (cents). Converting user
input through Python's Decimal avoids floating-point precision bugs such as
0.1 + 0.2 != 0.3 or 19.99 * 100 == 1998.9999999999998.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MINOR_UNIT_FACTOR = Decimal("100")


def to_cents(value: str | int | float | Decimal, *, allow_zero: bool = False) -> int:
    """Parse a user-supplied monetary amount into integer minor units (cents).

    Args:
        value: Amount such as "12.50", 12.5, Decimal("12.50"), or "$1,250.00".
        allow_zero: When False (default), zero and negative values raise ValueError.

    Returns:
        Exact integer cents rounded half-up to 2 decimal places.
    """
    if isinstance(value, bool):
        raise ValueError("Amount must be a numeric value, not a boolean.")

    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").lstrip("$€£¥₹₫฿₩").strip()
        if not cleaned:
            raise ValueError("Amount cannot be empty.")
        raw = cleaned
    else:
        raw = str(value)

    try:
        dec = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid monetary amount: {value!r}") from exc

    if not dec.is_finite():
        raise ValueError("Amount must be a finite number.")

    cents = int((dec * MINOR_UNIT_FACTOR).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if allow_zero:
        if cents < 0:
            raise ValueError("Amount cannot be negative.")
    elif cents <= 0:
        raise ValueError("Amount must be greater than zero.")
    return cents


def cents_to_decimal(amount_cents: int) -> Decimal:
    """Convert integer cents to a quantized Decimal value (e.g., 1250 -> Decimal('12.50'))."""
    if not isinstance(amount_cents, int) or isinstance(amount_cents, bool):
        raise ValueError("amount_cents must be an integer.")
    return (Decimal(amount_cents) / MINOR_UNIT_FACTOR).quantize(Decimal("0.01"))


def format_money(
    amount_cents: int,
    symbol: str = "$",
    *,
    show_sign: bool = False,
) -> str:
    """Format integer cents into a human-readable currency string.

    Examples:
        format_money(125050, "$") -> "$1,250.50"
        format_money(-4520, "$") -> "-$45.20"
        format_money(350000, "$", show_sign=True) -> "+$3,500.00"
    """
    dec = cents_to_decimal(amount_cents)
    abs_formatted = f"{abs(dec):,.2f}"
    if dec < 0:
        return f"-{symbol}{abs_formatted}"
    if show_sign and dec > 0:
        return f"+{symbol}{abs_formatted}"
    return f"{symbol}{abs_formatted}"
