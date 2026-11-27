"""What happens after an import (event from app/events.py), in this order:

1. evaluate the alarms (new alarms are e-mailed),
2. clear the analysis cache, because the data changed,
3. pre-compute the default views, so the first requests after the import are fast.

One listener instead of three, so the order is fixed. Only imports that added rows: a rejected
file or a file with only duplicates changes nothing.
"""

from sqlalchemy.orm import Session

from app.events import on_import_finished
from app.models import ImportRun
from app.routers.analysis import warm_cache
from app.services import cache
from app.services.alarms import evaluate_alarms
from app.services.analysis import Filters


@on_import_finished
def after_import(db: Session, run: ImportRun) -> None:
    if run.error is not None or run.rows_inserted == 0:
        return
    evaluate_alarms(db, Filters())
    cache.clear()
    warm_cache(db)
