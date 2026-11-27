"""Import of screw-process CSV files (service level).

Test data is invented but uses the delivered format (07_Datenbeschreibung.md):
semicolon, decimal comma, UTF-8 with BOM, ISO-8601 timestamps. Real data never goes into git.
"""

from datetime import datetime

from sqlalchemy import select

from app.models import ImportRun, ScrewResult
from app.services.imports import import_csv_file

# The 22 columns in the order of the delivered August file.
HEADER = (
    "production_timestamp;ingestion_batch;product_id;product_variant;fixture_carrier;"
    "screw_point_id;position_number;sequence_number;station;station_plc;description;"
    "status;plc_status;attempt_count;torque_min_nm;torque_max_nm;torque_actual_nm;"
    "torque_status;angle_min_deg;angle_max_deg;angle_actual_deg;angle_status"
)

# Invented screw case, OK on the first attempt: the status-10 and status-00 rows only
# differ in status and sequence_number (kickoff slide 3, observed in the August data).
ROWS = [
    "2026-08-03T10:00:00;test_batch;PRODUCT-T001;FS-TEST-01;201;A-FS-8;8;1;50;050;Test joint;"
    "10;I;1;10,2;13,8;12,05;00;10;200;47,5;00",
    "2026-08-03T10:00:00;test_batch;PRODUCT-T001;FS-TEST-01;201;A-FS-8;8;2;50;050;Test joint;"
    "00;I;1;10,2;13,8;12,05;00;10;200;47,5;00",
]


def write_csv(tmp_path, rows, name="test.csv"):
    """Write a CSV like the delivered files: UTF-8 with BOM and CRLF line endings."""
    path = tmp_path / name
    path.write_text("\r\n".join([HEADER, *rows]) + "\r\n", encoding="utf-8-sig", newline="")
    return path


def test_import_stores_every_row_with_parsed_values(db, tmp_path):
    import_csv_file(db, write_csv(tmp_path, ROWS))

    results = db.scalars(select(ScrewResult).order_by(ScrewResult.source_line)).all()
    assert len(results) == 2
    first = results[0]
    assert first.production_timestamp == datetime(2026, 8, 3, 10, 0, 0)
    assert first.status == "10"  # codes stay text: "00" must not become 0
    assert first.station_plc == "050"  # leading zero kept
    assert first.torque_actual_nm == 12.05  # decimal comma parsed
    assert first.angle_actual_deg == 47.5
    assert first.source_line == 2  # line 1 is the header
    assert results[1].status == "00"


def test_import_records_run_with_counts(db, tmp_path):
    import_csv_file(db, write_csv(tmp_path, ROWS))

    run = db.scalars(select(ImportRun)).one()
    assert run.file_name == "test.csv"
    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 2, 0, 0)
