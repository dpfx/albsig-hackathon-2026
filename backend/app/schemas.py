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
    IMPORT_FILE_NOT_FOUND = "import_file_not_found"
    IMPORT_RUN_NOT_FOUND = "import_run_not_found"


class ApiErrorDetail(BaseModel):
    code: ErrorCode
    params: dict[str, str | int | float] = Field(default_factory=dict)
    message: str = Field(description="German fallback for Swagger and logs; not shown in the UI.")


class ApiError(BaseModel):
    """Body of a domain error (4xx). Same top level as FastAPI's own errors: {"detail": …}."""

    detail: ApiErrorDetail


# --- Imports --------------------------------------------------------------------------------


class ImportRequest(BaseModel):
    """Start an import of a CSV or Excel file placed in the data folder (host: data/)."""

    file_name: str = Field(
        min_length=1,
        description="Plain file name in the data folder, e.g. 'august.csv' or 'wave_1.xlsx'.",
    )


class ImportRunOut(OrmModel):
    """One import of one file. rows_read = rows_inserted + duplicates + rejected."""

    id: int
    file_name: str
    started_at: datetime
    rows_read: int
    rows_inserted: int
    duplicates: int
    rejected: int
    error: str | None = Field(
        description="'invalid_header' if the whole file was rejected (no rows stored), else null."
    )


class DataFileOut(BaseModel):
    """An importable file (.csv or .xlsx) in the data folder."""

    file_name: str
    size_bytes: int
    imported: bool = Field(description="A run without error exists for this file name.")


class RejectedRowOut(OrmModel):
    """A row of an import that was not stored."""

    source_line: int = Field(
        description="Line number in the file or row number in the sheet (1 is the header)."
    )
    reason: str = Field(
        description="field_count, missing_value, invalid_timestamp, invalid_number, "
        "invalid_status, product_mismatch or duplicate_conflict."
    )
    raw_line: str = Field(
        description="The row as delivered; Excel cells written as the CSV would (';'-separated)."
    )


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
