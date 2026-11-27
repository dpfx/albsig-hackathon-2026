"""Event "import finished" (team decision 27.11., option B: decouple import and alarms).

The import emits import_finished(db, run) after its commit, also when the whole file was
rejected. Other parts listen with @on_import_finished in their own file (e.g. the alarm
evaluation of B+C); the import does not know them. Like Event::dispatch() with listeners in
Laravel, but in-process: no queue.
"""

from sqlalchemy import func, select

from app import events
from app.models import ScrewResult
from app.services.imports import import_file
from tests.conftest import engine
from tests.test_imports import ROWS, write_csv


def committed_rows() -> int:
    """Rows another connection can see, i.e. rows that are committed."""
    with engine.connect() as connection:
        return connection.scalar(select(func.count()).select_from(ScrewResult))


def test_import_emits_import_finished_after_commit(db, tmp_path):
    calls = []

    @events.on_import_finished
    def record(session, run):
        calls.append((run.rows_inserted, run.error, committed_rows()))

    import_file(db, write_csv(tmp_path, ROWS))

    # Called once with the run, and the new rows were already committed at that moment.
    assert calls == [(2, None, 2)]


def test_rejected_file_also_emits_import_finished(db, tmp_path):
    calls = []
    events.on_import_finished(lambda session, run: calls.append(run.error))
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")

    import_file(db, path)

    assert calls == ["invalid_header"]


def test_failing_listener_does_not_undo_the_import_or_stop_others(db, tmp_path):
    calls = []

    @events.on_import_finished
    def broken(session, run):
        raise RuntimeError("bug in a listener")

    events.on_import_finished(lambda session, run: calls.append(run.id))

    run = import_file(db, write_csv(tmp_path, ROWS))

    assert run.rows_inserted == 2
    assert committed_rows() == 2  # the import stays committed
    assert calls == [run.id]  # the next listener still ran
