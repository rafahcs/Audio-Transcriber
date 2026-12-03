from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    """Configuracao propria do worker; sem banco, para o healthcheck nao depender dele."""

    model_config = SettingsConfigDict(env_prefix="WORKER_", env_file=None, extra="ignore")

    poll_interval: float = Field(5, gt=0, le=60)
    heartbeat_file: Path = Path("/tmp/knowledge_hub_worker.heartbeat")
    # Deve passar de poll_interval mais o pior caso de uma volta do worker
    # (teste da conexao, nova conexao e consulta).
    heartbeat_max_age: float = Field(40, gt=0)

    @model_validator(mode="after")
    def _max_age_covers_interval(self) -> "WorkerSettings":
        if self.heartbeat_max_age <= 2 * self.poll_interval:
            raise ValueError("heartbeat_max_age deve ser maior que 2 * poll_interval")
        return self
