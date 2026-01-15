from __future__ import annotations

from fastapi import FastAPI

from services.data_services.app.routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="data_services")
    app.include_router(router)
    return app


app = create_app()
