"""Configuration module for the Finora personal finance web application.

Uses Python OOP (a base Config class and environment-specific subclasses)
so settings stay centralized and easy to swap between development and testing.
"""

from pathlib import Path
import os


# Base project directory (the folder containing this config.py file)
BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Base configuration shared across all environments."""

    # Application identity
    APP_NAME = "Finora"
    APP_TAGLINE = "Take control of your money."

    # Security (always override FINORA_SECRET_KEY via environment variable in production)
    SECRET_KEY = os.environ.get("FINORA_SECRET_KEY", "dev-secret-key-change-in-production")

    # Runtime flags
    DEBUG = False
    TESTING = False

    # SQLite database location (stored inside instance/ so data stays separate from code)
    INSTANCE_DIR = BASE_DIR / "instance"
    DATABASE_PATH = INSTANCE_DIR / "finora.db"

    # Monetary defaults
    # All money values will be stored as integer minor units (e.g., $12.50 -> 1250 cents)
    # to avoid floating-point rounding bugs.
    DEFAULT_CURRENCY = "USD"
    MINOR_UNIT_FACTOR = 100


class DevelopmentConfig(Config):
    """Configuration for local development."""

    DEBUG = os.environ.get("FLASK_DEBUG", "1") == "1"


class TestingConfig(Config):
    """Configuration for automated tests (uses an isolated database)."""

    TESTING = True
    DEBUG = False
    DATABASE_PATH = ":memory:"
