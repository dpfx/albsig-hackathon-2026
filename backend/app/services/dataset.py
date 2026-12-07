"""All screw results as pandas tables, loaded once per data state and kept in memory.

Why: every analysis endpoint needs (almost) all rows. Reading 640,000 rows into Python objects on
every request took 5-50 s; reading them once into pandas takes about 4 s and every analysis after
that is vectorised (milliseconds). The data only changes with an import, so the tables are kept
until the data state changes (key: data version of the import + highest row id, so rows added
without a new import run are seen too). After an import the listener loads them right away
(app/listeners.py), so no user waits for it.

Two tables:
- `rows`: one row per delivered status row (status 10 and 00), as stored.
- `first`: one row per screw case = its status-10 row, plus what the status-00 row says
  (`has_final`, `final_nok_reasons`) and why the first attempt failed (`rework_reasons`).
  Rates use the completed cases (`has_final`), process values the first attempts.

The rules themselves stay in kpi.py (`attempt_reasons`) and timeseries.py; this module only
applies them to whole columns.
"""

import threading
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ScrewResult
from app.services.imports import data_version
from app.services.kpi import PLC_OK, REASON_COLUMNS, attempt_reasons

TEXT_COLUMNS = (
    "ingestion_batch",
    "product_variant",
    "fixture_carrier",
    "screw_point_id",
    "station",
    "station_plc",
    "description",
    "status",
    "plc_status",
    "torque_status",
    "angle_status",
)
COLUMNS = (
    "production_timestamp",
    "product_id",
    "attempt_count",
    "torque_min_nm",
    "torque_max_nm",
    "torque_actual_nm",
    "angle_min_deg",
    "angle_max_deg",
    "angle_actual_deg",
    *TEXT_COLUMNS,
)
CASE_KEY = ["product_id", "screw_point_id"]


@dataclass
class Dataset:
    rows: pd.DataFrame
    first: pd.DataFrame

    @property
    def cases(self) -> pd.DataFrame:
        """Completed screw cases (status 10 and 00 exist); an open task does not count in rates."""
        return self.first[self.first["has_final"]]


def reasons_of(frame: pd.DataFrame) -> pd.Series:
    """attempt_reasons for every row as a tuple (empty = OK).

    Most rows carry no NOK sign at all; only the others go through the Python rule, so the rule
    exists once (kpi.py) and stays fast.
    """
    suspicious = (
        ~frame["plc_status"].isin(PLC_OK) | (frame["torque_status"] == "01") | (frame["angle_status"] == "01")
    ).to_numpy()
    result = pd.Series([()] * len(frame), index=frame.index, dtype=object)
    if suspicious.any():
        subset = frame.loc[suspicious, list(REASON_COLUMNS)].astype(object)
        result.loc[suspicious] = [tuple(attempt_reasons(row)) for row in subset.to_dict("records")]
    return result


def build_dataset(rows: pd.DataFrame) -> Dataset:
    rows = rows.copy()
    for column in TEXT_COLUMNS:
        rows[column] = rows[column].astype("category")
    rows["day"] = rows["production_timestamp"].dt.normalize()
    rows["reasons"] = reasons_of(rows)

    status = rows["status"].astype(str)
    first = rows[status == "10"].drop(columns=["status"])
    final = rows.loc[status == "00", [*CASE_KEY, "reasons"]].rename(columns={"reasons": "final_nok_reasons"})
    first = first.merge(final, on=CASE_KEY, how="left")
    first["has_final"] = first["final_nok_reasons"].notna()
    first["final_nok_reasons"] = [r if isinstance(r, tuple) else () for r in first["final_nok_reasons"]]
    first["final_nok"] = first["final_nok_reasons"].map(len) > 0
    reworked = first["attempt_count"] > 1
    # Why a reworked case needed another attempt, read from its first attempt (kpi.rework_reasons).
    first["rework_reasons"] = [
        (r or ("unexplained",)) if again else () for r, again in zip(first["reasons"], reworked, strict=True)
    ]
    first = first.drop(columns=["reasons"]).reset_index(drop=True)
    return Dataset(rows=rows, first=first)


def read_rows(db: Session) -> pd.DataFrame:
    query = select(*(getattr(ScrewResult, c) for c in COLUMNS))
    frame = pd.read_sql(query, db.connection())
    if frame.empty:
        frame = pd.DataFrame({c: pd.Series(dtype=object) for c in COLUMNS})
        frame["production_timestamp"] = pd.to_datetime(frame["production_timestamp"])
    return frame


_lock = threading.Lock()
_loaded: tuple[tuple, Dataset] | None = None
ENABLED = True  # tests switch the memory cache off (tests/conftest.py), like Redis


def state_key(db: Session) -> tuple:
    """Changes whenever rows were added: version of the latest import + highest row id."""
    return (data_version(db), db.execute(select(func.max(ScrewResult.id))).scalar())


def get_dataset(db: Session) -> Dataset:
    """The tables for the current data state (loaded at most once per state)."""
    global _loaded
    if not ENABLED:
        return build_dataset(read_rows(db))
    key = state_key(db)
    with _lock:
        if _loaded is None or _loaded[0] != key:
            _loaded = (key, build_dataset(read_rows(db)))
        return _loaded[1]


def to_float(value) -> float | None:
    """numpy/pandas number -> plain float for JSON; NaN -> None."""
    if value is None or (isinstance(value, float | np.floating) and np.isnan(value)):
        return None
    return float(value)
