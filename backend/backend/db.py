from collections.abc import Iterator

from sqlalchemy.orm import Session

from scraper.db import init_db, make_engine, make_session_factory
from backend.config import get_settings

_settings = get_settings()
_engine = make_engine(_settings.database_url)
_SessionFactory = make_session_factory(_engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a DB session."""
    session = _SessionFactory()
    try:
        yield session
    finally:
        session.close()


def init_schema() -> None:
    """Create any missing tables on startup. Idempotent; never drops data."""
    init_db(_engine)
