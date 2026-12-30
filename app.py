"""Main Flask application entry point for Finora.

Uses the Application Factory pattern so development, testing, and production
can each instantiate a cleanly configured Flask app with isolated databases.
"""

from datetime import date
from pathlib import Path
from flask import Flask, jsonify, render_template, request

from config import Config, DevelopmentConfig
from database import DatabaseManager
from models import PAYMENT_METHOD_LABELS
from routes import api_bp, pages_bp
from services import (
    AnalyticsService,
    BudgetService,
    CURRENCY_CATALOG,
    ExpenseService,
    SettingsService,
    VALID_DATE_FORMATS,
)


def create_app(config_class: type[Config] = DevelopmentConfig) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    # Ensure the instance/ folder exists when using a file-based SQLite database
    db_path = app.config.get("DATABASE_PATH")
    if isinstance(db_path, Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)

    # Stage 2: Database layer
    db_manager = DatabaseManager(db_path)
    db_manager.initialize_database()
    app.extensions["db"] = db_manager

    # Stage 4: Business logic service layer
    app.extensions["expense_service"] = ExpenseService(db_manager)
    app.extensions["budget_service"] = BudgetService(db_manager)
    app.extensions["analytics_service"] = AnalyticsService(db_manager)
    app.extensions["settings_service"] = SettingsService(db_manager)

    # Stage 5: Flask blueprints (HTML views + JSON REST API)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    @app.context_processor
    def inject_global_template_context():
        settings_svc: SettingsService = app.extensions["settings_service"]
        current_settings = settings_svc.get_all()
        today = date.today()
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "settings": current_settings,
            "currency_symbol": current_settings.get("currency_symbol", "$"),
            "current_theme": current_settings.get("theme", "light"),
            "today_iso": today.isoformat(),
            "current_year": today.year,
            "current_month": today.month,
            "currency_catalog": CURRENCY_CATALOG,
            "date_formats": sorted(VALID_DATE_FORMATS),
            "payment_method_labels": PAYMENT_METHOD_LABELS,
        }

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Resource not found."}), 404
        return render_template("error.html", code=404, title="Page not found", message="The page you're looking for doesn't exist or has been moved."), 404

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "An unexpected server error occurred."}), 500
        return render_template("error.html", code=500, title="Something went wrong", message="An unexpected error occurred. Please try again."), 500

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(debug=application.config["DEBUG"])
