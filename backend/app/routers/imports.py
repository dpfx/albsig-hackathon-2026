"""Import endpoints (team decision 4, option B).

CSV and Excel files are placed in the data folder (host folder data/, mounted at /data) and
imported by file name. The routes stay thin; the import logic lives in app/services/imports.py.
"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.config import get_data_dir
from app.db import DbSession
from app.errors import api_error
from app.models import ImportRejectedRow, ImportRun
from app.schemas import (
    ApiError,
    DataFileOut,
    ErrorCode,
    ImportRequest,
    ImportRunOut,
    RejectedRowOut,
)
from app.services.imports import IMPORT_SUFFIXES, import_file

router = APIRouter(prefix="/imports", tags=["imports"])

# Use as a parameter type, like DbSession: the data folder, swappable in tests.
DataDir = Annotated[Path, Depends(get_data_dir)]


@router.get("/files", response_model=list[DataFileOut])
def list_data_files(db: DbSession, data_dir: DataDir):
    """Importable files (.csv, .xlsx) in the data folder, sorted by name, and whether each was
    imported successfully."""
    imported = set(db.scalars(select(ImportRun.file_name).where(ImportRun.error.is_(None))))
    return [
        DataFileOut(
            file_name=path.name, size_bytes=path.stat().st_size, imported=path.name in imported
        )
        for path in sorted(data_dir.iterdir())
        if path.suffix in IMPORT_SUFFIXES and path.is_file()
    ]


@router.post(
    "",
    response_model=ImportRunOut,
    status_code=201,
    responses={404: {"model": ApiError, "description": "Datei nicht gefunden."}},
)
def start_import(payload: ImportRequest, db: DbSession, data_dir: DataDir):
    """Import one CSV or Excel file from the data folder and return the run with its counters.

    Only plain file names of .csv or .xlsx files in the data folder are accepted. A file with a
    wrong header still creates a run (201) with `error` set and no rows stored.
    """
    path = data_dir / payload.file_name
    # Only plain file names: "../x.csv", "sub/x.csv" and "/etc/passwd" differ from their own .name
    if (
        Path(payload.file_name).name != payload.file_name
        or path.suffix not in IMPORT_SUFFIXES
        or not path.is_file()
    ):
        raise api_error(
            404,
            ErrorCode.IMPORT_FILE_NOT_FOUND,
            "Datei nicht gefunden.",
            file_name=payload.file_name,
        )
    return import_file(db, path)


@router.get("", response_model=list[ImportRunOut])
def list_import_runs(db: DbSession):
    """All imports, newest first."""
    return db.scalars(select(ImportRun).order_by(ImportRun.id.desc())).all()


@router.get(
    "/{run_id}/rejected",
    response_model=list[RejectedRowOut],
    responses={404: {"model": ApiError, "description": "Import nicht gefunden."}},
)
def list_rejected_rows(run_id: int, db: DbSession):
    """Rows of one import that were not stored, by line number, with reason code and raw text."""
    if db.get(ImportRun, run_id) is None:
        raise api_error(
            404, ErrorCode.IMPORT_RUN_NOT_FOUND, "Import nicht gefunden.", run_id=run_id
        )
    query = (
        select(ImportRejectedRow)
        .where(ImportRejectedRow.import_run_id == run_id)
        .order_by(ImportRejectedRow.source_line)
    )
    return db.scalars(query).all()
