"""Runtime configuration, read from environment variables (12-factor style)."""
import os

DEFAULT_DATABASE_URL = "sqlite:///./student_lockers.db"


def get_database_url() -> str:
    """Database URL from DATABASE_URL, falling back to a local SQLite file."""
    return os.getenv("DATABASE_URL", "").strip() or DEFAULT_DATABASE_URL


def get_app_version() -> str:
    """Build identifier (git SHA in CI/CD builds, 'dev' locally)."""
    return os.getenv("APP_VERSION", "").strip() or "dev"
