"""Import of screw-process files (CSV or Excel) into the database.

CSV format from 07_Datenbeschreibung.md: semicolon, decimal comma, UTF-8 with BOM, ISO-8601
timestamps. The csv module reads row by row, so every row keeps its line number.

Excel (.xlsx): wave 1 arrived as an Excel file with the same 22 columns, but Excel stores codes
and measurements as numbers (status 0 instead of "00", station_plc 50 instead of "050"). Each
cell is turned back into the text the CSV would contain (xlsx_text); from there both formats
share the same validation, duplicate rule and counters.

Validation (team decision 3) checks whether data is technically readable, not whether a screw
was OK. A header that differs from CSV_COLUMNS rejects the whole file ("invalid_header"). A bad
row is rejected on its own with a reason code: field_count, missing_value, invalid_timestamp,
invalid_number, invalid_status, product_mismatch (a product keeps one variant and timestamp:
observed for every product in August, a team rule; the first known value wins; the carrier was
removed after the organisers' answer on 27.11.; to relax it further, edit PRODUCT_COLUMNS and
re-import the file). Unknown plc/torque/angle codes, placeholder values (0, 99.99,
999.99) and values outside min-max are stored as delivered: they are quality information.

Duplicate rule (team decision 2): a row is identified by product_id + screw_point_id + status.
- key not stored yet                → insert
- key stored with identical values  → skip, count as duplicate
- key stored with different values  → never overwrite; reject with reason "duplicate_conflict"
The same applies within one file: the first row with a key wins.

After the commit the import announces events.import_finished(db, run), also for a rejected
file. Listeners live in other modules (e.g. the alarm evaluation of B+C); see app/events.py.
"""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.events import import_finished
from app.models import ImportRejectedRow, ImportRun, ScrewResult

# The 22 columns of the delivered files, in file order.
CSV_COLUMNS = [
    "production_timestamp",
    "ingestion_batch",
    "product_id",
    "product_variant",
    "fixture_carrier",
    "screw_point_id",
    "position_number",
    "sequence_number",
    "station",
    "station_plc",
    "description",
    "status",
    "plc_status",
    "attempt_count",
    "torque_min_nm",
    "torque_max_nm",
    "torque_actual_nm",
    "torque_status",
    "angle_min_deg",
    "angle_max_deg",
    "angle_actual_deg",
    "angle_status",
]

# Columns converted to numbers; all other columns stay text exactly as delivered.
INT_COLUMNS = {"position_number", "sequence_number", "attempt_count"}
FLOAT_COLUMNS = {
    "torque_min_nm",
    "torque_max_nm",
    "torque_actual_nm",
    "angle_min_deg",
    "angle_max_deg",
    "angle_actual_deg",
}

# Status 10 = first attempt, 00 = final result (07_Datenbeschreibung.md).
VALID_STATUSES = {"10", "00"}

# File types the import reads (wave 1 arrived as .xlsx).
IMPORT_SUFFIXES = {".csv", ".xlsx"}

# Excel stores these codes as numbers (wave 1: status 0, station_plc 50). Digits as in the
# delivered CSV (observed in August): status codes have 2, station_plc has 3.
ZERO_PADDED = {"status": 2, "torque_status": 2, "angle_status": 2, "station_plc": 3}

# Constant per product: observed for every product in August, team rule (decision 3).
# Not the carrier: organisers, 27.11., a carrier can take any product, so a product
# is not always on the same carrier.
PRODUCT_COLUMNS = ("product_variant", "production_timestamp")

Key = tuple[str, str, str]  # (product_id, screw_point_id, status)


class ImportRejected(Exception):
    """A file or row that cannot be imported; reason is a stable code (team decision 3)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class ImportRow:
    """One row read from a CSV or Excel file: converted values or the reason it was rejected."""

    line: int  # line number in the file (line 1 is the header)
    raw: str  # the row as delivered (its values joined with ";")
    values: dict | None = None  # converted values, one per CSV column
    error: str | None = None  # reason code if the row cannot be imported


def import_file(db: Session, path: Path) -> ImportRun:
    """Import one CSV or Excel file in one transaction and record the run with its counters.

    Announces events.import_finished after the commit (listeners: grep on_import_finished)."""
    run = ImportRun(file_name=path.name)
    db.add(run)
    db.flush()  # INSERT now so run.id exists for the rows below (still inside the transaction)

    try:
        rows = read_rows(path)
    except ImportRejected as problem:  # the whole file: nothing is imported
        run.error = problem.reason
        db.commit()
        import_finished(db, run)  # also announced: listeners decide what to do
        return run

    valid = [row for row in rows if row.values is not None]
    known = existing_rows(db, {row.values["product_id"] for row in valid})
    products = {key[0]: product_context(values) for key, values in known.items()}

    new_rows = []
    rejected = []
    duplicates = 0
    for row in rows:
        if row.error is not None:  # failed validation (decision 3)
            rejected.append(rejection(run, row, row.error))
            continue
        key = (row.values["product_id"], row.values["screw_point_id"], row.values["status"])
        if key not in known:
            product_id, context = row.values["product_id"], product_context(row.values)
            if products.get(product_id, context) != context:  # known with another context
                rejected.append(rejection(run, row, "product_mismatch"))
                continue
            products[product_id] = context  # the first known value wins
            known[key] = row.values  # later rows with this key are compared against this one
            new_rows.append({**row.values, "source_line": row.line, "import_run_id": run.id})
        elif known[key] == row.values:
            duplicates += 1
        else:
            rejected.append(rejection(run, row, "duplicate_conflict"))

    if new_rows:
        db.execute(insert(ScrewResult), new_rows)  # one bulk insert, like Model::insert($rows)
    db.add_all(rejected)
    run.rows_read = len(rows)
    run.rows_inserted = len(new_rows)
    run.duplicates = duplicates
    run.rejected = len(rejected)
    db.commit()  # all or nothing
    import_finished(db, run)  # after the commit, so listeners see the new rows
    return run


def data_version(db: Session) -> tuple[int, datetime] | None:
    """The current state of screw_results, e.g. as part of a cache key; None before any import.

    Only the import writes screw_results, and rows are never changed or deleted, so the latest
    import that added rows identifies the data. Imports without new rows (only duplicates, a
    rejected file) keep the version. started_at keeps it unique after `make reset-db`, when the
    ids start at 1 again. One small query on import_runs (a few rows), about 1 ms.
    """
    latest = db.execute(
        select(ImportRun.id, ImportRun.started_at)
        .where(ImportRun.rows_inserted > 0)
        .order_by(ImportRun.id.desc())
        .limit(1)
    ).first()
    return (latest.id, latest.started_at) if latest else None


def read_rows(path: Path) -> list[ImportRow]:
    """Read all rows of a CSV or Excel file. Raises ImportRejected("invalid_header")."""
    lines = xlsx_lines(path) if path.suffix == ".xlsx" else csv_lines(path)
    first = next(lines, None)  # None for an empty file
    if first is None or first[1] != CSV_COLUMNS:
        raise ImportRejected("invalid_header")
    rows = []
    for line, values in lines:
        row = ImportRow(line=line, raw=";".join(values))
        try:
            row.values = parse_row(values)
        except ImportRejected as problem:
            row.error = problem.reason
        rows.append(row)
    return rows


def csv_lines(path: Path) -> Iterator[tuple[int, list[str]]]:
    """(line number, values) for every line of a CSV file, the header included."""
    with path.open(encoding="utf-8-sig", newline="") as file:  # utf-8-sig strips the BOM
        reader = csv.reader(file, delimiter=";")
        for values in reader:
            yield reader.line_num, values  # real line number in the file


def xlsx_lines(path: Path) -> Iterator[tuple[int, list[str]]]:
    """(row number, values) for every row of the first sheet, as the CSV would write them."""
    workbook = load_workbook(path, read_only=True)
    try:
        rows = workbook.worksheets[0].iter_rows(values_only=True)
        header = [xlsx_text("", cell) for cell in next(rows, ())]
        yield 1, header
        for number, cells in enumerate(rows, start=2):
            yield number, [xlsx_text(column, cell) for column, cell in zip(header, cells)]
    finally:
        workbook.close()


def xlsx_text(column: str, value: object) -> str:
    """One Excel cell as the CSV would write it (Excel stores codes and measurements as numbers)."""
    if value is None:
        return ""  # an empty cell, rejected as missing_value like an empty CSV field
    if isinstance(value, str):
        return value
    if column in ZERO_PADDED and float(value).is_integer():
        return f"{int(value):0{ZERO_PADDED[column]}d}"  # 0 → "00", 50 → "050"
    if column in FLOAT_COLUMNS:
        return repr(float(value)).replace(".", ",")  # 10.2 → "10,2" (decimal comma)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))  # 214.0 → "214"
    return str(value)


def parse_row(values: list[str]) -> dict:
    """Check and convert one CSV row; codes stay text. Raises ImportRejected with the reason."""
    if len(values) != len(CSV_COLUMNS):
        raise ImportRejected("field_count")
    if any(value.strip() == "" for value in values):
        raise ImportRejected("missing_value")

    row: dict = dict(zip(CSV_COLUMNS, values))
    try:
        row["production_timestamp"] = datetime.fromisoformat(row["production_timestamp"])
    except ValueError:
        raise ImportRejected("invalid_timestamp") from None
    try:
        for column in INT_COLUMNS:
            row[column] = int(row[column])
        for column in FLOAT_COLUMNS:
            row[column] = float(row[column].replace(",", "."))  # decimal comma
    except ValueError:
        raise ImportRejected("invalid_number") from None
    if row["status"] not in VALID_STATUSES:
        raise ImportRejected("invalid_status")
    return row


def product_context(values: dict) -> tuple:
    """The values that must be the same in every row of a product (PRODUCT_COLUMNS)."""
    return tuple(values[column] for column in PRODUCT_COLUMNS)


def rejection(run: ImportRun, row: ImportRow, reason: str) -> ImportRejectedRow:
    """A rejected row with its line number, raw text and reason code."""
    return ImportRejectedRow(
        import_run_id=run.id, source_line=row.line, reason=reason, raw_line=row.raw
    )


def existing_rows(db: Session, product_ids: set[str]) -> dict[Key, dict]:
    """Stored values of these products by key (one query instead of one per row)."""
    if not product_ids:
        return {}
    columns = [getattr(ScrewResult, name) for name in CSV_COLUMNS]
    query = select(*columns).where(ScrewResult.product_id.in_(product_ids))
    return {
        (row.product_id, row.screw_point_id, row.status): row._asdict()
        for row in db.execute(query)
    }
