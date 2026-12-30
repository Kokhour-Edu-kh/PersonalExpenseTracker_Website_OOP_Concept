"""Stage 1 verification tests: project layout and configuration."""

from pathlib import Path

from config import BASE_DIR, Config, DevelopmentConfig, TestingConfig


REQUIRED_DIRS = [
    "database",
    "models",
    "services",
    "routes",
    "templates",
    "static/css",
    "static/js",
    "tests",
    "instance",
]

REQUIRED_FILES = [
    "app.py",
    "config.py",
    "requirements.txt",
    ".env.example",
    ".gitignore",
    "README.md",
    "database/__init__.py",
    "models/__init__.py",
    "services/__init__.py",
    "routes/__init__.py",
    "tests/__init__.py",
]


def test_required_directories_exist():
    for rel_path in REQUIRED_DIRS:
        target = BASE_DIR / rel_path
        assert target.is_dir(), f"Missing directory: {rel_path}"


def test_required_files_exist():
    for rel_path in REQUIRED_FILES:
        target = BASE_DIR / rel_path
        assert target.is_file(), f"Missing file: {rel_path}"


def test_config_values():
    assert Config.APP_NAME == "Finora"
    assert Config.APP_TAGLINE == "Take control of your money."
    assert Config.MINOR_UNIT_FACTOR == 100
    assert isinstance(Config.DATABASE_PATH, Path)
    assert Config.DATABASE_PATH.name == "finora.db"
    assert Config.DATABASE_PATH.parent.name == "instance"


def test_config_inheritance():
    assert issubclass(DevelopmentConfig, Config)
    assert issubclass(TestingConfig, Config)
    assert TestingConfig.TESTING is True
    assert TestingConfig.DEBUG is False
    assert TestingConfig.DATABASE_PATH == ":memory:"


def test_flask_app_factory_creates_testing_app():
    from app import create_app

    app = create_app(TestingConfig)
    assert app.config["APP_NAME"] == "Finora"
    assert app.config["TESTING"] is True
    assert app.config["DEBUG"] is False
    assert app.config["DATABASE_PATH"] == ":memory:"
