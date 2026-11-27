"""In-process events: one part of the backend announces that something happened, other parts
react without the first one knowing them (like Laravel's Event::dispatch() with listeners).

Team decision 27.11.: the import announces "import finished"; the alarm evaluation (B+C) listens
in its own file. Synchronous, same process: no queue, no extra service.

    @on_import_finished
    def evaluate_after_import(db: Session, run: ImportRun) -> None:
        if run.error is None and run.rows_inserted > 0:
            ...

Rules for listeners:
- They run after the import is committed, in the same request, in registration order.
- They get every run, also rejected files (run.error is set); each listener decides itself.
- They commit their own changes.
- An exception in a listener is logged and rolled back; it does not undo the import and the
  next listener still runs. The work can be redone by hand (e.g. POST /api/alarms/evaluate).
"""

import logging
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.models import ImportRun

logger = logging.getLogger(__name__)

ImportListener = Callable[[Session, ImportRun], None]

_import_finished: list[ImportListener] = []


def on_import_finished(listener: ImportListener) -> ImportListener:
    """Register a listener (usable as a decorator)."""
    _import_finished.append(listener)
    return listener


def import_finished(db: Session, run: ImportRun) -> None:
    """Announce a finished import to all listeners. Call only after the import is committed."""
    for listener in _import_finished:
        try:
            listener(db, run)
        except Exception:
            logger.exception("Listener %s failed after import run %s", listener.__name__, run.id)
            db.rollback()  # discards only the listener's uncommitted changes
