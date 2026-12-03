import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from knowledge_hub.core.db import get_db, ping_database
from knowledge_hub.core.health import get_database_check
from knowledge_hub.main import create_app

ROOT = Path(__file__).resolve().parent.parent


def ensure_test_database(url: str | None) -> str:
    """Recusa qualquer URL ausente ou cujo banco nao termine em _test."""
    if not url:
        raise ValueError("TEST_DATABASE_URL nao definida")
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise ValueError("O banco de testes deve ter nome terminado em '_test'")
    return url


def alembic_config(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = url
    return cfg


@pytest.fixture(scope="session")
def test_database_url() -> str:
    try:
        return ensure_test_database(os.environ.get("TEST_DATABASE_URL"))
    except ValueError as exc:
        pytest.exit(str(exc), returncode=2)


@pytest.fixture(scope="session")
def engine(test_database_url: str) -> Iterator[Engine]:
    command.upgrade(alembic_config(test_database_url), "head")
    eng = create_engine(test_database_url)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def app(db_session: Session, engine: Engine):
    application = create_app()

    def _override() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = _override
    # O /health nao usa get_db: verifica o banco de testes real.
    application.dependency_overrides[get_database_check] = lambda: (lambda: ping_database(engine))
    return application


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)
