"""FastAPI application. All routes live under /api; Swagger UI at /api/docs."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app import listeners  # noqa: F401  registers the after-import listener
from app.routers import alarms, analysis, examples, health, imports, notifications, zones
from app.services import cache

logging.basicConfig(level=logging.INFO)



@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # The cache key knows the data version but not the code: after a code change (reload,
    # deployment) cached results could come from the old logic. So every start begins empty.
    cache.clear()
    yield


app = FastAPI(
    lifespan=lifespan,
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
api.include_router(zones.router)
app.include_router(api)
