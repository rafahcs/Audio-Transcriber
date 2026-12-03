import ast
import logging
from pathlib import Path

import httpx
import pytest

from knowledge_hub_ui.client import MESSAGES, ApiStatus, check_api
from knowledge_hub_ui.config import load_ui_settings

UI_DIR = Path(__file__).resolve().parent.parent / "knowledge_hub_ui"
BASE = "http://api:8000"


def _transport(response: httpx.Response) -> httpx.MockTransport:
    return httpx.MockTransport(lambda request: response)


@pytest.mark.parametrize("base_url", [BASE, BASE + "/"])
def test_ok(base_url):
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, json={"status": "ok", "database": "ok"})

    assert check_api(base_url, 1, httpx.MockTransport(handler)) is ApiStatus.OK
    assert paths == ["/health"]


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(503, json={"status": "degraded"}), ApiStatus.DEGRADED),
        (httpx.Response(500), ApiStatus.UNAVAILABLE),
        (httpx.Response(200, text="<html>"), ApiStatus.UNAVAILABLE),
        (httpx.Response(200, json=["ok"]), ApiStatus.UNAVAILABLE),
    ],
)
def test_other_responses(response, expected):
    assert check_api(BASE, 1, _transport(response)) is expected


def test_connection_error_does_not_leak(caplog):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("api:8000 refused")

    caplog.set_level(logging.DEBUG)
    assert check_api(BASE, 1, httpx.MockTransport(handler)) is ApiStatus.UNAVAILABLE
    assert "ConnectError" in caplog.text
    assert "api:8000" not in caplog.text


def test_messages_have_no_internal_details():
    assert set(MESSAGES) == set(ApiStatus)
    for message in MESSAGES.values():
        for forbidden in ("http", "api:", "Traceback", "mysql", "Exception"):
            assert forbidden not in message


def test_default_settings():
    settings = load_ui_settings({})
    assert settings.api_base_url == BASE
    assert settings.api_timeout == 10.0


@pytest.mark.parametrize(
    "env",
    [
        {"API_BASE_URL": "ftp://x"},
        {"API_BASE_URL": "http://"},
        {"API_BASE_URL": "http://u:p@api:8000"},
        {"API_TIMEOUT": "0"},
        {"API_TIMEOUT": "31"},
        {"API_TIMEOUT": "abc"},
        {"API_TIMEOUT": "nan"},
    ],
)
def test_invalid_settings(env):
    with pytest.raises(ValueError):
        load_ui_settings(env)


def test_ui_is_isolated_from_backend():
    files = list(UI_DIR.rglob("*.py"))
    assert files
    forbidden = {"knowledge_hub", "sqlalchemy", "pymysql", "alembic"}
    for path in files:
        source = path.read_text(encoding="utf-8")
        assert "DATABASE_URL" not in source and "MYSQL" not in source, path.name
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert name.split(".")[0] not in forbidden, f"{path.name}: {name}"
