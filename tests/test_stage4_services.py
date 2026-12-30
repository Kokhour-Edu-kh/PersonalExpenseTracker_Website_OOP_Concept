"""Stage 4 verification tests: ExpenseService, BudgetService, AnalyticsService, SettingsService."""

import pytest

from database import DatabaseManager
from services import (
    AnalyticsService,
    BudgetService,
    ConflictError,
    ExpenseService,
    NotFoundError,
    SettingsService,
    ValidationError,
)


@pytest.fixture
def services():
    db = DatabaseManager(":memory:")
    db.initialize_database()
    yield (
        ExpenseService(db),
        BudgetService(db),
        AnalyticsService(db),
        SettingsService(db),
    )
    db.close()


def test_transaction_crud_and_type_matching(services):
    expenses, _, _, _ = services
    food = next(c for c in expenses.list_categories("expense") if c.name == "Food & Dining")
    salary = next(c for c in expenses.list_categories("income") if c.name == "Salary")

    # Mismatched category type must raise ValidationError
    with pytest.raises(ValidationError):
        expenses.create_transaction(
            category_id=salary.id,
            tx_type="expense",
            amount="15.00",
            description="Wrong category type",
            transaction_date="2026-12-10",
        )

    created = expenses.create_transaction(
        category_id=food.id,
        tx_type="expense",
        amount="32.75",
        description="Thai Curry Dinner",
        transaction_date="2026-12-10",
        payment_method="card",
    )
    assert created.amount_cents == 3275

    updated = expenses.update_transaction(
        created.id,
        category_id=food.id,
        tx_type="expense",
        amount="40.00",
        description="Thai Curry Dinner + Drinks",
        transaction_date="2026-12-11",
        payment_method="digital_wallet",
    )
    assert updated.amount_cents == 4000
    assert updated.description == "Thai Curry Dinner + Drinks"

    csv_text = expenses.export_transactions_csv(search="Thai")
    assert "Thai Curry Dinner + Drinks" in csv_text
    assert "-$40.00" in csv_text

    expenses.delete_transaction(created.id)
    with pytest.raises(NotFoundError):
        expenses.get_transaction(created.id)


def test_category_conflict_protection(services):
    expenses, _, _, _ = services
    custom = expenses.create_category("Books", "expense", color="#3B82F6")
    with pytest.raises(ConflictError):
        expenses.create_category("Books", "expense")

    expenses.create_transaction(
        category_id=custom.id,
        tx_type="expense",
        amount="18.00",
        description="Python OOP Guide",
        transaction_date="2026-12-12",
    )
    with pytest.raises(ConflictError):
        expenses.delete_category(custom.id)


def test_budget_service_and_analytics_calculations(services):
    expenses, budgets, analytics, _ = services
    food = next(c for c in expenses.list_categories("expense") if c.name == "Food & Dining")
    salary = next(c for c in expenses.list_categories("income") if c.name == "Salary")

    # Income category budgets must be rejected
    with pytest.raises(ValidationError):
        budgets.create_or_update_budget(category_id=salary.id, year=2026, month=12, limit_amount="1000")

    budgets.create_or_update_budget(category_id=food.id, year=2026, month=12, limit_amount="200.00")
    expenses.create_transaction(
        category_id=salary.id,
        tx_type="income",
        amount="3000.00",
        description="Salary",
        transaction_date="2026-12-01",
    )
    expenses.create_transaction(
        category_id=food.id,
        tx_type="expense",
        amount="170.00",
        description="Groceries",
        transaction_date="2026-12-05",
    )

    budget_summary = budgets.get_budget_summary(2026, 12, alert_pct=80)
    assert budget_summary["total_limit_cents"] == 20000
    assert budget_summary["total_spent_cents"] == 17000
    assert budget_summary["warning_count"] == 1
    assert budget_summary["exceeded_count"] == 0

    dash = analytics.get_dashboard_summary(2026, 12)
    assert dash["income_cents"] == 300000
    assert dash["expense_cents"] == 17000
    assert dash["net_cents"] == 283000


def test_settings_service_updates_and_validation(services):
    _, _, _, settings = services
    updated = settings.update_preferences(
        {"currency": "EUR", "theme": "dark", "monthly_budget_alert_pct": 75}
    )
    assert updated["currency"] == "EUR"
    assert updated["currency_symbol"] == "€"
    assert updated["theme"] == "dark"
    assert settings.get_budget_alert_pct() == 75

    with pytest.raises(ValidationError):
        settings.update_preferences({"currency": "ZZZ"})
    with pytest.raises(ValidationError):
        settings.update_preferences({"monthly_budget_alert_pct": 5})


def test_sample_data_loader_and_clear(services):
    expenses, budgets, _, _ = services
    stats = expenses.load_sample_data()
    assert stats["transactions"] > 40
    assert stats["budgets"] > 0

    # Calling twice must raise ConflictError
    with pytest.raises(ConflictError):
        expenses.load_sample_data()

    deleted = expenses.clear_all_transactions()
    assert deleted == stats["transactions"]
    assert expenses.list_transactions() == []
