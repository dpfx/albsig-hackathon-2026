from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import DbSession
from app.schemas import Health

router = APIRouter(tags=["system"])


@router.get("/health", response_model=Health)
def health(db: DbSession) -> Health:
    """Is the backend running, is the database reachable, and which migration is applied?"""
    try:
        migrated = db.scalar(text("SELECT to_regclass('alembic_version')")) is not None
        revision = db.scalar(text("SELECT version_num FROM alembic_version")) if migrated else None
    except SQLAlchemyError:
        return Health(status="degraded", database=False, migration=None)
    return Health(status="ok", database=True, migration=revision)
