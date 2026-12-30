"""HTML page routes (Jinja2 views) for Finora."""

import calendar
from datetime import date
from flask import Blueprint, render_template, request

from models import PAYMENT_METHOD_LABELS
from routes.helpers import (
    get_analytics_service,
    get_budget_service,
    get_expense_service,
    get_settings_service,
    parse_period_params,
)
from services import ValidationError

pages_bp = Blueprint("pages", __name__)


def _safe_period() -> tuple[int, int]:
    try:
        return parse_period_params(request)
    except ValidationError:
        today = date.today()
        return today.year, today.month


@pages_bp.route("/")
def dashboard():
    year, month = _safe_period()
    settings = get_settings_service()
    symbol = settings.get_currency_symbol()
    alert_pct = settings.get_budget_alert_pct()
    analytics = get_analytics_service()
    expenses = get_expense_service()
    budgets = get_budget_service()

    summary = analytics.get_dashboard_summary(year, month, symbol=symbol)
    recent_transactions = expenses.list_transactions(limit=6, sort="date_desc")
    budget_summary = budgets.get_budget_summary(year, month, symbol=symbol, alert_pct=alert_pct)
    categories = [c.to_dict() for c in expenses.list_categories()]

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        page_title="Dashboard",
        selected_year=year,
        selected_month=month,
        summary=summary,
        recent_transactions=[t.to_dict(symbol=symbol) for t in recent_transactions],
        budget_summary=budget_summary,
        categories=categories,
        months=list(enumerate(calendar.month_name))[1:],
    )


@pages_bp.route("/transactions")
def transactions():
    expenses = get_expense_service()
    categories = [c.to_dict() for c in expenses.list_categories()]
    return render_template(
        "transactions.html",
        active_page="transactions",
        page_title="Transactions",
        categories=categories,
        payment_methods=PAYMENT_METHOD_LABELS,
    )


@pages_bp.route("/budgets")
def budgets():
    year, month = _safe_period()
    expenses = get_expense_service()
    expense_categories = [c.to_dict() for c in expenses.list_categories("expense")]
    all_categories = [c.to_dict() for c in expenses.list_categories()]
    return render_template(
        "budgets.html",
        active_page="budgets",
        page_title="Budgets",
        selected_year=year,
        selected_month=month,
        expense_categories=expense_categories,
        categories=all_categories,
        months=list(enumerate(calendar.month_name))[1:],
    )


@pages_bp.route("/analytics")
def analytics():
    year, month = _safe_period()
    expenses = get_expense_service()
    categories = [c.to_dict() for c in expenses.list_categories()]
    return render_template(
        "analytics.html",
        active_page="analytics",
        page_title="Analytics",
        selected_year=year,
        selected_month=month,
        categories=categories,
        months=list(enumerate(calendar.month_name))[1:],
    )


@pages_bp.route("/categories")
def categories():
    expenses = get_expense_service()
    return render_template(
        "categories.html",
        active_page="categories",
        page_title="Categories",
        categories=[c.to_dict() for c in expenses.list_categories()],
    )


@pages_bp.route("/settings")
def settings():
    expenses = get_expense_service()
    return render_template(
        "settings.html",
        active_page="settings",
        page_title="Settings",
        categories=[c.to_dict() for c in expenses.list_categories()],
    )
