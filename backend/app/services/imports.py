"""Import of screw-process CSV files into the database.

File format from 07_Datenbeschreibung.md: semicolon, decimal comma, UTF-8 with BOM,
ISO-8601 timestamps. The csv module reads row by row, so every row keeps its line number.
"""

import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.models import ImportRun, ScrewResult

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


def import_csv_file(db: Session, path: Path) -> ImportRun:
    """Import one CSV file in one transaction and record the run with its counters."""
    run = ImportRun(file_name=path.name)
    db.add(run)
    db.flush()  # INSERT now so run.id exists for the rows below (still inside the transaction)

    rows = []
    with path.open(encoding="utf-8-sig", newline="") as file:  # utf-8-sig strips the BOM
        reader = csv.reader(file, delimiter=";")
        header = next(reader)
        for values in reader:
            row = parse_row(dict(zip(header, values)))
            row["import_run_id"] = run.id
            row["source_line"] = reader.line_num  # real line number in the file
            rows.append(row)

    if rows:
        db.execute(insert(ScrewResult), rows)  # one bulk insert, like Model::insert($rows)
    run.rows_read = run.rows_inserted = len(rows)
    db.commit()  # all or nothing
    return run


def parse_row(raw: dict[str, str]) -> dict:
    """Convert the text values of one CSV row; codes stay text."""
    row: dict = dict(raw)
    row["production_timestamp"] = datetime.fromisoformat(raw["production_timestamp"])
    for column in INT_COLUMNS:
        row[column] = int(raw[column])
    for column in FLOAT_COLUMNS:
        row[column] = float(raw[column].replace(",", "."))  # decimal comma
    return row
