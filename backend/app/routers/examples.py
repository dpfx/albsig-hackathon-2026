"""EXAMPLE endpoints showing the basic patterns. Delete when no longer needed.

- list:    read rows from the database and return them
- create:  validate a JSON body, insert a row
- delete:  remove a row, 404 with a German message if it doesn't exist
- summary: load rows into pandas and calculate something in Python
"""

import pandas as pd
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import DbSession
from app.models import Example
from app.schemas import ExampleCreate, ExampleOut, ExampleSummary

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
    # FastAPI only sees the HTTPException at runtime; listing it here puts it in Swagger.
    responses={404: {"description": "Beispiel nicht gefunden."}},
)
def delete_example(example_id: int, db: DbSession) -> None:
    """Delete one example."""
    example = db.get(Example, example_id)
    if example is None:
        raise HTTPException(status_code=404, detail="Beispiel nicht gefunden.")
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
