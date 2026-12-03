import logging
import signal
import threading
from collections.abc import Callable
from pathlib import Path
from types import FrameType
from typing import Any

from pydantic import ValidationError
from knowledge_hub.core.config import get_settings
from knowledge_hub.core.db import get_engine, ping_database
from knowledge_hub.worker.config import WorkerSettings

logger = logging.getLogger("knowledge_hub.worker")


def install_signal_handlers(stop: threading.Event) -> dict[signal.Signals, Any]:
    """Faz SIGTERM/SIGINT pedirem a parada; devolve os handlers anteriores."""

    def _handle(signum: int, frame: FrameType | None) -> None:
        stop.set()

    return {sig: signal.signal(sig, _handle) for sig in (signal.SIGTERM, signal.SIGINT)}


class Worker:
    def __init__(
        self,
        check_db: Callable[[], None],
        heartbeat_file: Path,
        poll_interval: float,
        stop: threading.Event,
    ) -> None:
        self._check_db = check_db
        self._heartbeat_file = heartbeat_file
        self._poll_interval = poll_interval
        self._stop = stop
        self._database_down = False

    def run_once(self) -> None:
        try:
            self._check_db()
        except Exception as exc:
            # So o nome da classe: a mensagem pode conter host, usuario ou URL.
            if self._database_down:
                logger.debug("banco continua indisponível (%s)", type(exc).__name__)
            else:
                logger.warning("banco indisponível (%s)", type(exc).__name__)
            self._database_down = True
        else:
            if self._database_down:
                logger.info("banco disponível novamente")
            else:
                logger.debug("banco disponível")
            self._database_down = False
        # O heartbeat mede se o laco esta vivo, nao o estado do banco.
        self._heartbeat_file.touch()

    def run(self) -> int:
        while not self._stop.is_set():
            self.run_once()
            self._stop.wait(self._poll_interval)
        self._heartbeat_file.unlink(missing_ok=True)
        logger.info("worker encerrado")
        return 0


def main() -> int:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        logging.getLogger().setLevel(get_settings().log_level)
        settings = WorkerSettings()
    except ValidationError as exc:
        fields = sorted({".".join(map(str, e["loc"])) or "geral" for e in exc.errors()})
        logger.error("configuração inválida (campos: %s)", ", ".join(fields))
        return 2

    logger.info(
        "worker iniciado (intervalo=%ss); nenhuma fila configurada", settings.poll_interval
    )
    stop = threading.Event()
    install_signal_handlers(stop)
    try:
        engine = get_engine()
        worker = Worker(
            lambda: ping_database(engine),
            settings.heartbeat_file,
            settings.poll_interval,
            stop,
        )
        return worker.run()
    finally:
        if get_engine.cache_info().currsize:
            get_engine().dispose()
