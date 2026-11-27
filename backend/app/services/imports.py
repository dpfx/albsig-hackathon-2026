"""Import of screw-process CSV files into the database.

File format from 07_Datenbeschreibung.md: semicolon, decimal comma, UTF-8 with BOM,
ISO-8601 timestamps. The csv module reads row by row, so every row keeps its line number.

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
"""

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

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
class CsvRow:
    """One row read from a CSV file: either converted values or the reason it was rejected."""

    line: int  # line number in the file (line 1 is the header)
    raw: str  # the row as delivered (its values joined with ";")
    values: dict | None = None  # converted values, one per CSV column
    error: str | None = None  # reason code if the row cannot be imported


def import_csv_file(db: Session, path: Path) -> ImportRun:
    """Import one CSV file in one transaction and record the run with its counters."""
    run = ImportRun(file_name=path.name)
    db.add(run)
    db.flush()  # INSERT now so run.id exists for the rows below (still inside the transaction)

    try:
        rows = read_rows(path)
    except ImportRejected as problem:  # the whole file: nothing is imported
        run.error = problem.reason
        db.commit()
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
    return run


def read_rows(path: Path) -> list[CsvRow]:
    """Read all rows of a CSV file. Raises ImportRejected("invalid_header") for a wrong header."""
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as file:  # utf-8-sig strips the BOM
        reader = csv.reader(file, delimiter=";")
        header = next(reader, None)  # None for an empty file
        if header != CSV_COLUMNS:
            raise ImportRejected("invalid_header")
        for values in reader:
            row = CsvRow(line=reader.line_num, raw=";".join(values))  # real line number
            try:
                row.values = parse_row(values)
            except ImportRejected as problem:
                row.error = problem.reason
            rows.append(row)
    return rows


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


def rejection(run: ImportRun, row: CsvRow, reason: str) -> ImportRejectedRow:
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
