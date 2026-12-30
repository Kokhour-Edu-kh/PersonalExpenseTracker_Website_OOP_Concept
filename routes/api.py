"""RESTful JSON API blueprint powering Finora's interactive frontend."""

from datetime import date
from flask import Blueprint, Response, jsonify, request

from models import format_money
from routes.helpers import (
    get_analytics_service,
    get_budget_service,
    get_expense_service,
    get_settings_service,
    json_service_error,
    parse_period_params,
)
from services import ServiceError, ValidationError

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return data


def _optional_int(raw: str | None) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValidationError(f"Expected a whole number, got {raw!r}.") from exc


# ------------------------------------------------------------------
# Dashboard & Analytics
# ------------------------------------------------------------------

@api_bp.route("/dashboard", methods=["GET"])
def api_dashboard():
    try:
        year, month = parse_period_params(request)
        settings = get_settings_service()
        symbol = settings.get_currency_symbol()
        alert_pct = settings.get_budget_alert_pct()
        analytics = get_analytics_service()
        expenses = get_expense_service()
        budgets = get_budget_service()

        summary = analytics.get_dashboard_summary(year, month, symbol=symbol)
        recent = [t.to_dict(symbol=symbol) for t in expenses.list_transactions(limit=6, sort="date_desc")]
        breakdown = analytics.get_category_breakdown(year, month, tx_type="expense", symbol=symbol)
        cashflow = analytics.get_monthly_cashflow(months=6, end_year=year, end_month=month, symbol=symbol)
        budget_summary = budgets.get_budget_summary(year, month, symbol=symbol, alert_pct=alert_pct)

        return jsonify(
            {
                "ok": True,
                "summary": summary,
                "recent_transactions": recent,
                "expense_breakdown": breakdown,
                "cashflow": cashflow,
                "budget_summary": budget_summary,
                "currency_symbol": symbol,
            }
        )
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/analytics", methods=["GET"])
def api_analytics():
    try:
        year, month = parse_period_params(request)
        months = _optional_int(request.args.get("months")) or 6
        settings = get_settings_service()
        symbol = settings.get_currency_symbol()
        analytics = get_analytics_service()

        return jsonify(
            {
                "ok": True,
                "summary": analytics.get_dashboard_summary(year, month, symbol=symbol),
                "cashflow": analytics.get_monthly_cashflow(
                    months=months, end_year=year, end_month=month, symbol=symbol
                ),
                "expense_breakdown": analytics.get_category_breakdown(
                    year, month, tx_type="expense", symbol=symbol
                ),
                "income_breakdown": analytics.get_category_breakdown(
                    year, month, tx_type="income", symbol=symbol
                ),
                "daily_spending": analytics.get_daily_spending(year, month, symbol=symbol),
                "payment_methods": analytics.get_payment_method_breakdown(year, month, symbol=symbol),
                "currency_symbol": symbol,
            }
        )
    except ServiceError as exc:
        return json_service_error(exc)


# ------------------------------------------------------------------
# Transactions CRUD + Filtering + CSV Export
# ------------------------------------------------------------------

@api_bp.route("/transactions", methods=["GET"])
def api_list_transactions():
    try:
        settings = get_settings_service()
        symbol = settings.get_currency_symbol()
        expenses = get_expense_service()

        items = expenses.list_transactions(
            search=request.args.get("search"),
            tx_type=request.args.get("type"),
            category_id=_optional_int(request.args.get("category_id")),
            payment_method=request.args.get("payment_method"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
            sort=request.args.get("sort", "date_desc"),
            limit=_optional_int(request.args.get("limit")),
        )
        income_cents = sum(t.amount_cents for t in items if t.type == "income")
        expense_cents = sum(t.amount_cents for t in items if t.type == "expense")
        net_cents = income_cents - expense_cents

        return jsonify(
            {
                "ok": True,
                "count": len(items),
                "transactions": [t.to_dict(symbol=symbol) for t in items],
                "totals": {
                    "income_cents": income_cents,
                    "formatted_income": format_money(income_cents, symbol=symbol),
                    "expense_cents": expense_cents,
                    "formatted_expense": format_money(expense_cents, symbol=symbol),
                    "net_cents": net_cents,
                    "formatted_net": format_money(net_cents, symbol=symbol, show_sign=True),
                },
            }
        )
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/transactions/<int:tx_id>", methods=["GET"])
def api_get_transaction(tx_id: int):
    try:
        symbol = get_settings_service().get_currency_symbol()
        tx = get_expense_service().get_transaction(tx_id)
        return jsonify({"ok": True, "transaction": tx.to_dict(symbol=symbol)})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/transactions", methods=["POST"])
def api_create_transaction():
    try:
        data = _json_body()
        symbol = get_settings_service().get_currency_symbol()
        tx = get_expense_service().create_transaction(
            category_id=data.get("category_id"),
            tx_type=data.get("type", ""),
            amount=data.get("amount"),
            description=data.get("description", ""),
            transaction_date=data.get("transaction_date", date.today().isoformat()),
            notes=data.get("notes", ""),
            payment_method=data.get("payment_method", "card"),
        )
        return jsonify({"ok": True, "transaction": tx.to_dict(symbol=symbol)}), 201
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/transactions/<int:tx_id>", methods=["PUT"])
def api_update_transaction(tx_id: int):
    try:
        data = _json_body()
        symbol = get_settings_service().get_currency_symbol()
        tx = get_expense_service().update_transaction(
            tx_id,
            category_id=data.get("category_id"),
            tx_type=data.get("type", ""),
            amount=data.get("amount"),
            description=data.get("description", ""),
            transaction_date=data.get("transaction_date", date.today().isoformat()),
            notes=data.get("notes", ""),
            payment_method=data.get("payment_method", "card"),
        )
        return jsonify({"ok": True, "transaction": tx.to_dict(symbol=symbol)})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/transactions/<int:tx_id>", methods=["DELETE"])
def api_delete_transaction(tx_id: int):
    try:
        get_expense_service().delete_transaction(tx_id)
        return jsonify({"ok": True, "deleted_id": tx_id})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/transactions/export", methods=["GET"])
def api_export_transactions():
    try:
        symbol = get_settings_service().get_currency_symbol()
        csv_content = get_expense_service().export_transactions_csv(
            symbol=symbol,
            search=request.args.get("search"),
            tx_type=request.args.get("type"),
            category_id=_optional_int(request.args.get("category_id")),
            payment_method=request.args.get("payment_method"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        filename = f"finora-transactions-{date.today().isoformat()}.csv"
        return Response(
            csv_content,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ServiceError as exc:
        return json_service_error(exc)


# ------------------------------------------------------------------
# Categories CRUD
# ------------------------------------------------------------------

@api_bp.route("/categories", methods=["GET"])
def api_list_categories():
    try:
        expenses = get_expense_service()
        if request.args.get("with_counts") == "1":
            symbol = get_settings_service().get_currency_symbol()
            items = expenses.list_categories_with_counts()
            for item in items:
                item["formatted_total"] = format_money(item["total_cents"], symbol=symbol)
            return jsonify({"ok": True, "categories": items})

        items = expenses.list_categories(request.args.get("type"))
        return jsonify({"ok": True, "categories": [c.to_dict() for c in items]})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/categories", methods=["POST"])
def api_create_category():
    try:
        data = _json_body()
        cat = get_expense_service().create_category(
            name=data.get("name", ""),
            category_type=data.get("type", ""),
            color=data.get("color", "#10B981"),
            icon=data.get("icon", "tag"),
        )
        return jsonify({"ok": True, "category": cat.to_dict()}), 201
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/categories/<int:category_id>", methods=["PUT"])
def api_update_category(category_id: int):
    try:
        data = _json_body()
        cat = get_expense_service().update_category(
            category_id,
            name=data.get("name", ""),
            color=data.get("color", "#10B981"),
            icon=data.get("icon", "tag"),
        )
        return jsonify({"ok": True, "category": cat.to_dict()})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/categories/<int:category_id>", methods=["DELETE"])
def api_delete_category(category_id: int):
    try:
        get_expense_service().delete_category(category_id)
        return jsonify({"ok": True, "deleted_id": category_id})
    except ServiceError as exc:
        return json_service_error(exc)


# ------------------------------------------------------------------
# Budgets CRUD
# ------------------------------------------------------------------

@api_bp.route("/budgets", methods=["GET"])
def api_list_budgets():
    try:
        year, month = parse_period_params(request)
        settings = get_settings_service()
        summary = get_budget_service().get_budget_summary(
            year,
            month,
            symbol=settings.get_currency_symbol(),
            alert_pct=settings.get_budget_alert_pct(),
        )
        return jsonify({"ok": True, "summary": summary, "budgets": summary["items"]})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/budgets", methods=["POST"])
def api_upsert_budget():
    try:
        data = _json_body()
        settings = get_settings_service()
        budget = get_budget_service().create_or_update_budget(
            category_id=data.get("category_id"),
            year=data.get("year", date.today().year),
            month=data.get("month", date.today().month),
            limit_amount=data.get("limit_amount"),
        )
        return (
            jsonify(
                {
                    "ok": True,
                    "budget": budget.to_dict(
                        symbol=settings.get_currency_symbol(),
                        alert_pct=settings.get_budget_alert_pct(),
                    ),
                }
            ),
            201,
        )
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/budgets/<int:budget_id>", methods=["DELETE"])
def api_delete_budget(budget_id: int):
    try:
        get_budget_service().delete_budget(budget_id)
        return jsonify({"ok": True, "deleted_id": budget_id})
    except ServiceError as exc:
        return json_service_error(exc)


# ------------------------------------------------------------------
# Settings & Data Tools
# ------------------------------------------------------------------

@api_bp.route("/settings", methods=["GET"])
def api_get_settings():
    return jsonify({"ok": True, "settings": get_settings_service().get_all()})


@api_bp.route("/settings", methods=["PUT"])
def api_update_settings():
    try:
        data = _json_body()
        updated = get_settings_service().update_preferences(data)
        return jsonify({"ok": True, "settings": updated})
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/settings/sample-data", methods=["POST"])
def api_load_sample_data():
    try:
        stats = get_expense_service().load_sample_data()
        return jsonify({"ok": True, "loaded": stats}), 201
    except ServiceError as exc:
        return json_service_error(exc)


@api_bp.route("/settings/transactions", methods=["DELETE"])
def api_clear_transactions():
    deleted = get_expense_service().clear_all_transactions()
    return jsonify({"ok": True, "deleted_count": deleted})
