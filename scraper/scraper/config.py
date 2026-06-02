import os

from dotenv import load_dotenv

load_dotenv()

_DEFAULT_SQLITE = "sqlite+pysqlite:///:memory:"


def get_database_url() -> str:
    """Return the DB URL from env, defaulting to in-memory SQLite."""
    return os.environ.get("DATABASE_URL", _DEFAULT_SQLITE)
