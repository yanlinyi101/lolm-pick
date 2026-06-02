import os

from scraper.config import get_database_url


def test_get_database_url_reads_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h:5432/db")
    assert get_database_url() == "postgresql+psycopg://u:p@h:5432/db"


def test_get_database_url_defaults_to_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert get_database_url() == "sqlite+pysqlite:///:memory:"
