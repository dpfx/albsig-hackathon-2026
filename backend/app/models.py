"""Database tables as Python classes (SQLAlchemy ORM).

After changing a model, create a migration:  make migration m="describe the change"
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Example(Base):
    """EXAMPLE table showing the pattern. Delete it (and its router, schemas, tests) when no longer needed."""

    __tablename__ = "example"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    value: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
