from fastapi import FastAPI

from knowledge_hub.core.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="Knowledge Hub")
    app.include_router(health_router)
    return app
