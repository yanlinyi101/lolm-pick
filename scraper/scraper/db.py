from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from scraper.config import get_database_url


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None):
    return create_engine(url or get_database_url(), future=True)


def make_session_factory(engine):
    return sessionmaker(bind=engine, future=True, expire_on_commit=False)


def init_db(engine) -> None:
    """Create all tables. Safe to call repeatedly."""
    Base.metadata.create_all(engine)
