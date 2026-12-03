import logging
from enum import StrEnum

import httpx

logger = logging.getLogger("knowledge_hub_ui")


class ApiStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


MESSAGES: dict[ApiStatus, str] = {
    ApiStatus.OK: "API disponível.",
    ApiStatus.DEGRADED: "API disponível, mas o banco de dados está indisponível.",
    ApiStatus.UNAVAILABLE: "API indisponível no momento.",
}


def check_api(
    base_url: str, timeout: float, transport: httpx.BaseTransport | None = None
) -> ApiStatus:
    """Consulta GET /health. Nunca propaga excecao."""
    try:
        with httpx.Client(timeout=timeout, transport=transport) as client:
            response = client.get(f"{base_url.rstrip('/')}/health")
        if response.status_code == 503:
            return ApiStatus.DEGRADED
        if response.status_code == 200:
            body = response.json()
            if isinstance(body, dict) and body.get("status") == "ok":
                return ApiStatus.OK
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        logger.warning("falha ao consultar a API (%s)", type(exc).__name__)
    return ApiStatus.UNAVAILABLE
