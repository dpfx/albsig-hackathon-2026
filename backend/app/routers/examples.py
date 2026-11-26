"""EXAMPLE endpoints showing the basic patterns. Delete when no longer needed.

- list:    read rows from the database and return them
- create:  validate a JSON body, insert a row
- delete:  remove a row, 404 with an error code if it doesn't exist
- summary: load rows into pandas and calculate something in Python
"""

import pandas as pd
from fastapi import APIRouter
from sqlalchemy import select

from app.db import DbSession
from app.errors import api_error
from app.models import Example
from app.schemas import ApiError, ErrorCode, ExampleCreate, ExampleOut, ExampleSummary

router = APIRouter(prefix="/examples", tags=["examples"])


@router.get("", response_model=list[ExampleOut])
def list_examples(db: DbSession):
    """All examples, oldest first."""
    return db.scalars(select(Example).order_by(Example.id)).all()


@router.post("", response_model=ExampleOut, status_code=201)
def create_example(payload: ExampleCreate, db: DbSession):
    """Create an example. FastAPI has already validated `payload` against ExampleCreate."""
    example = Example(**payload.model_dump())
    db.add(example)
    db.commit()
    db.refresh(example)
    return example


@router.delete(
    "/{example_id}",
    status_code=204,
    # FastAPI only sees the error at runtime; listing it here puts it in Swagger and the TS types.
    responses={404: {"model": ApiError, "description": "Beispiel nicht gefunden."}},
)
def delete_example(example_id: int, db: DbSession) -> None:
    """Delete one example."""
    example = db.get(Example, example_id)
    if example is None:
        raise api_error(
            404, ErrorCode.EXAMPLE_NOT_FOUND, "Beispiel nicht gefunden.", example_id=example_id
        )
    db.delete(example)
    db.commit()


@router.get("/summary", response_model=ExampleSummary)
def summarize_examples(db: DbSession) -> ExampleSummary:
    """Count, mean and median of all values, calculated with pandas."""
    frame = pd.read_sql(select(Example.value), db.connection())
    if frame.empty:
        return ExampleSummary(count=0, mean=None, median=None)
    return ExampleSummary(
        count=len(frame),
        mean=float(frame["value"].mean()),
        median=float(frame["value"].median()),
    )
