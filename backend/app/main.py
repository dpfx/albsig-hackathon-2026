"""FastAPI application. All routes live under /api; Swagger UI at /api/docs."""

import logging

from fastapi import APIRouter, FastAPI

from app import listeners  # noqa: F401  registers the after-import listener
from app.routers import alarms, analysis, examples, health, imports, notifications

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Hackathon API",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

api = APIRouter(prefix="/api")
api.include_router(health.router)
api.include_router(examples.router)  # EXAMPLE
api.include_router(imports.router)
api.include_router(analysis.router)
api.include_router(alarms.router)
api.include_router(notifications.router)
app.include_router(api)
