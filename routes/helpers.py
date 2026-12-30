"""Shared route utilities for Finora blueprints."""

from datetime import date
from flask import Request, Response, current_app, jsonify

from services import (
    AnalyticsService,
    BudgetService,
    ConflictError,
    ExpenseService,
    NotFoundError,
    ServiceError,
    SettingsService,
    ValidationError,
)


def get_expense_service() -> ExpenseService:
    return current_app.extensions["expense_service"]


def get_budget_service() -> BudgetService:
    return current_app.extensions["budget_service"]


def get_analytics_service() -> AnalyticsService:
    return current_app.extensions["analytics_service"]


def get_settings_service() -> SettingsService:
    return current_app.extensions["settings_service"]


def parse_period_params(req: Request) -> tuple[int, int]:
    """Parse optional ?year=YYYY&month=MM query parameters, defaulting to today."""
    today = date.today()
    raw_year = req.args.get("year")
    raw_month = req.args.get("month")
    try:
        year = int(raw_year) if raw_year else today.year
        month = int(raw_month) if raw_month else today.month
    except ValueError as exc:
        raise ValidationError("Year and month must be valid numbers.") from exc

    if not (2000 <= year <= 2100):
        raise ValidationError("Year must be between 2000 and 2100.")
    if not (1 <= month <= 12):
        raise ValidationError("Month must be between 1 and 12.")
    return year, month


def json_service_error(exc: ServiceError) -> tuple[Response, int]:
    """Translate domain service exceptions into clean JSON HTTP responses."""
    if isinstance(exc, NotFoundError):
        status = 404
    elif isinstance(exc, ConflictError):
        status = 409
    else:
        status = 400
    return jsonify({"ok": False, "error": str(exc)}), status
