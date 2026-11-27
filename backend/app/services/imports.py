"""Import of screw-process CSV files into the database.

File format from 07_Datenbeschreibung.md: semicolon, decimal comma, UTF-8 with BOM,
ISO-8601 timestamps. The csv module reads row by row, so every row keeps its line number.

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

Key = tuple[str, str, str]  # (product_id, screw_point_id, status)


@dataclass
class CsvRow:
    """One row read from a CSV file."""

    line: int  # line number in the file (line 1 is the header)
    raw: str  # the row as delivered (its values joined with ";")
    values: dict  # converted values, one per CSV column


def import_csv_file(db: Session, path: Path) -> ImportRun:
    """Import one CSV file in one transaction and record the run with its counters."""
    run = ImportRun(file_name=path.name)
    db.add(run)
    db.flush()  # INSERT now so run.id exists for the rows below (still inside the transaction)

    rows = read_rows(path)
    known = existing_rows(db, {row.values["product_id"] for row in rows})

    new_rows = []
    rejected = []
    duplicates = 0
    for row in rows:
        key = (row.values["product_id"], row.values["screw_point_id"], row.values["status"])
        if key not in known:
            known[key] = row.values  # later rows with this key are compared against this one
            new_rows.append({**row.values, "source_line": row.line, "import_run_id": run.id})
        elif known[key] == row.values:
            duplicates += 1
        else:
            rejected.append(
                ImportRejectedRow(
                    import_run_id=run.id,
                    source_line=row.line,
                    reason="duplicate_conflict",
                    raw_line=row.raw,
                )
            )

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
    """Read and convert all rows of a CSV file; each row keeps its line number and raw text."""
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as file:  # utf-8-sig strips the BOM
        reader = csv.reader(file, delimiter=";")
        header = next(reader)
        for values in reader:
            rows.append(
                CsvRow(
                    line=reader.line_num,  # real line number in the file
                    raw=";".join(values),
                    values=parse_row(dict(zip(header, values))),
                )
            )
    return rows


def parse_row(raw: dict[str, str]) -> dict:
    """Convert the text values of one CSV row; codes stay text."""
    row: dict = dict(raw)
    row["production_timestamp"] = datetime.fromisoformat(raw["production_timestamp"])
    for column in INT_COLUMNS:
        row[column] = int(raw[column])
    for column in FLOAT_COLUMNS:
        row[column] = float(raw[column].replace(",", "."))  # decimal comma
    return row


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
