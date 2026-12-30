"""Stage 3 verification tests: OOP domain models and safe money helpers."""

from decimal import Decimal
import pytest

from models import Budget, Category, Setting, Transaction, cents_to_decimal, format_money, to_cents


def test_to_cents_handles_floats_and_strings_accurately():
    assert to_cents("19.99") == 1999
    assert to_cents(19.99) == 1999
    assert to_cents("$1,250.50") == 125050
    assert to_cents(Decimal("0.1") + Decimal("0.2")) == 30
    assert to_cents("0", allow_zero=True) == 0


def test_to_cents_rejects_invalid_values():
    for bad in ("", "abc", 0, -5, "NaN", "inf", True):
        with pytest.raises(ValueError):
            to_cents(bad)


def test_format_money_and_decimal_conversion():
    assert cents_to_decimal(1250) == Decimal("12.50")
    assert format_money(125050, "$") == "$1,250.50"
    assert format_money(-4520, "$") == "-$45.20"
    assert format_money(350000, "$", show_sign=True) == "+$3,500.00"


def test_category_model_validation_and_serialization():
    cat = Category(name="  Travel  ", type="Expense", color="#0ea5e9", icon="plane")
    assert cat.name == "Travel"
    assert cat.type == "expense"
    assert cat.color == "#0EA5E9"
    assert cat.to_dict()["name"] == "Travel"

    with pytest.raises(ValueError):
        Category(name="", type="expense")
    with pytest.raises(ValueError):
        Category(name="Bad Color", type="expense", color="blue")
    with pytest.raises(ValueError):
        Category(name="Bad Type", type="other")


def test_transaction_model_validation_and_properties():
    tx = Transaction(
        category_id=1,
        type="expense",
        amount_cents=2450,
        description="Coffee beans",
        transaction_date="2026-12-15",
        payment_method="digital_wallet",
    )
    assert tx.amount == Decimal("24.50")
    assert tx.signed_amount_cents == -2450
    assert tx.payment_method_label == "Digital Wallet"
    assert tx.format_amount("$", show_sign=True) == "-$24.50"

    # Rejects impossible calendar dates
    with pytest.raises(ValueError):
        Transaction(
            category_id=1,
            type="expense",
            amount_cents=100,
            description="Impossible date",
            transaction_date="2026-02-30",
        )


def test_budget_model_progress_and_status():
    healthy = Budget(category_id=1, year=2026, month=12, limit_cents=50000, spent_cents=25000)
    assert healthy.utilization_pct == 50.0
    assert healthy.remaining_cents == 25000
    assert healthy.get_status(80) == "healthy"
    assert healthy.period_label == "December 2026"

    warning = Budget(category_id=1, year=2026, month=12, limit_cents=50000, spent_cents=42500)
    assert warning.get_status(80) == "warning"

    exceeded = Budget(category_id=1, year=2026, month=12, limit_cents=50000, spent_cents=60000)
    assert exceeded.is_over_budget is True
    assert exceeded.remaining_cents == -10000
    assert exceeded.progress_bar_pct == 100.0
    assert exceeded.get_status(80) == "exceeded"


def test_setting_model_validation():
    s = Setting(key="currency", value="USD")
    assert s.to_dict()["key"] == "currency"
    with pytest.raises(ValueError):
        Setting(key="  ", value="x")
