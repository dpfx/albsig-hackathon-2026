"""Test fixtures. Tests run against a separate database (<name>_test), never the dev data."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app import events
from app.services import cache, dataset
from app.db import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]  # set in compose.yaml from .env
engine = create_engine(TEST_DATABASE_URL)
TestingSession = sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def schema() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Iterator[Session]:
    with TestingSession() as session:
        yield session
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def no_event_listeners(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test starts without event listeners (e.g. the alarm evaluation after an import),
    so tests don't trigger each other's work. A test that needs a listener registers its own;
    monkeypatch restores the real list afterwards."""
    monkeypatch.setattr(events, "_import_finished", [])


@pytest.fixture(autouse=True)
def no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests run without Redis, so cached results never leak between tests. A test that checks
    the cache puts in its own fake client."""
    monkeypatch.setattr(cache, "get_client", lambda: None)


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def no_dataset_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests add rows without a new import run; the in-memory tables are loaded on every request
    instead (services/dataset.py), so no test sees another test's data."""
    monkeypatch.setattr(dataset, "ENABLED", False)
