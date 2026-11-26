"""Shapes of API requests and responses (Pydantic).

FastAPI validates requests and responses against these classes and documents them in the
OpenAPI spec (Swagger), from which the frontend's TypeScript types are generated.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrmModel(BaseModel):
    """Base for response schemas that are filled directly from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    migration: str | None


# --- Errors ---------------------------------------------------------------------------------


class ErrorCode(StrEnum):
    """Stable codes for domain errors. The UI shows its own text per code
    (frontend/messages/de.json); `make check` reports a code without a text."""

    EXAMPLE_NOT_FOUND = "example_not_found"  # EXAMPLE


class ApiErrorDetail(BaseModel):
    code: ErrorCode
    params: dict[str, str | int | float] = Field(default_factory=dict)
    message: str = Field(description="German fallback for Swagger and logs; not shown in the UI.")


class ApiError(BaseModel):
    """Body of a domain error (4xx). Same top level as FastAPI's own errors: {"detail": …}."""

    detail: ApiErrorDetail


# --- EXAMPLE --------------------------------------------------------------------------------


class ExampleCreate(BaseModel):
    """Request body for creating an example. Invalid input is rejected with HTTP 422."""

    name: str = Field(min_length=1, max_length=100)
    value: float


class ExampleOut(OrmModel):
    id: int
    name: str
    value: float
    created_at: datetime


class ExampleSummary(BaseModel):
    count: int
    mean: float | None
    median: float | None
