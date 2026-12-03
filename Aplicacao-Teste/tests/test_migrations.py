from alembic import command
from sqlalchemy import text

from tests.conftest import alembic_config


def _versions(engine) -> list[str]:
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text("SELECT version_num FROM alembic_version"))]


def test_baseline_applied(engine):
    assert "0001" in _versions(engine)


def test_database_charset_and_collation(engine):
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME "
                "FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = DATABASE()"
            )
        ).one()
    assert row[0] == "utf8mb4"
    assert row[1] == "utf8mb4_0900_ai_ci"


def test_connection_charset(engine):
    with engine.connect() as conn:
        assert conn.execute(text("SELECT @@character_set_connection")).scalar_one() == "utf8mb4"


def test_strict_sql_mode(engine):
    with engine.connect() as conn:
        assert "STRICT_TRANS_TABLES" in conn.execute(text("SELECT @@sql_mode")).scalar_one()


def test_downgrade_and_upgrade(engine, test_database_url):
    cfg = alembic_config(test_database_url)
    command.downgrade(cfg, "base")
    assert _versions(engine) == []
    command.upgrade(cfg, "head")
    assert "0001" in _versions(engine)
