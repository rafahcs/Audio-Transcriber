import pytest
from pydantic import ValidationError

from knowledge_hub.core.config import Settings
from tests.conftest import ensure_test_database

URL = "placeholder://u:p@h/db"


def test_missing_database_url_fails(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_log_level_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_environment_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("ENVIRONMENT", "staging")
    with pytest.raises(ValidationError):
        Settings()


def test_valid_settings(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("ENVIRONMENT", "test")
    s = Settings()
    assert s.log_level == "DEBUG"
    assert s.environment == "test"


def test_guard_rejects_non_test_database():
    with pytest.raises(ValueError):
        ensure_test_database("mysql+pymysql://u:p@h:3306/knowledge_hub")
    with pytest.raises(ValueError):
        ensure_test_database(None)


def test_guard_accepts_test_database():
    url = "mysql+pymysql://u:p@h:3306/knowledge_hub_test"
    assert ensure_test_database(url) == url
