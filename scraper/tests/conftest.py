import pytest

from scraper.db import init_db, make_engine, make_session_factory


@pytest.fixture
def session():
    """In-memory SQLite session with all tables created."""
    engine = make_engine("sqlite+pysqlite:///:memory:")
    init_db(engine)
    factory = make_session_factory(engine)
    sess = factory()
    try:
        yield sess
    finally:
        sess.close()
