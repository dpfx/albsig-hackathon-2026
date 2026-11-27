"""Import of screw-process CSV files (service level).

Test data is invented but uses the delivered format (07_Datenbeschreibung.md):
semicolon, decimal comma, UTF-8 with BOM, ISO-8601 timestamps. Real data never goes into git.
"""

from datetime import datetime

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select

from app.models import ImportRejectedRow, ImportRun, ScrewResult
from app.services.imports import data_version, import_file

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
    import_file(db, write_csv(tmp_path, ROWS))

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
    import_file(db, write_csv(tmp_path, ROWS))

    run = db.scalars(select(ImportRun)).one()
    assert run.file_name == "test.csv"
    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 2, 0, 0)


# Duplicate rule (decision 2, HANDOFF): key product_id + screw_point_id + status;
# an identical row is skipped and counted, never stored twice.


def test_reimporting_the_same_file_adds_nothing_and_counts_duplicates(db, tmp_path):
    path = write_csv(tmp_path, ROWS)
    import_file(db, path)

    second = import_file(db, path)

    assert (second.rows_read, second.rows_inserted, second.duplicates, second.rejected) == (
        2,
        0,
        2,
        0,
    )
    assert db.scalar(select(func.count()).select_from(ScrewResult)) == 2


def test_identical_row_twice_in_one_file_is_stored_once(db, tmp_path):
    run = import_file(db, write_csv(tmp_path, [ROWS[0], ROWS[0]]))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 1, 1, 0)
    assert db.scalar(select(func.count()).select_from(ScrewResult)) == 1


# Same key with different values is a conflict: never overwrite, reject with a reason.


def test_conflicting_duplicate_is_rejected_and_original_kept(db, tmp_path):
    import_file(db, write_csv(tmp_path, ROWS))
    changed = ROWS[0].replace(";12,05;", ";13,00;")  # same key, different torque

    second = import_file(db, write_csv(tmp_path, [changed, ROWS[1]], name="wave.csv"))

    assert (second.rows_read, second.rows_inserted, second.duplicates, second.rejected) == (
        2,
        0,
        1,
        1,
    )
    rejected = db.scalars(select(ImportRejectedRow)).one()
    assert (rejected.import_run_id, rejected.source_line, rejected.reason) == (
        second.id,
        2,
        "duplicate_conflict",
    )
    assert rejected.raw_line == changed
    stored = db.scalars(select(ScrewResult).where(ScrewResult.status == "10")).one()
    assert stored.torque_actual_nm == 12.05  # original kept, nothing overwritten


def test_conflicting_row_in_same_file_is_rejected_and_first_wins(db, tmp_path):
    changed = ROWS[0].replace(";12,05;", ";13,00;")

    run = import_file(db, write_csv(tmp_path, [ROWS[0], changed]))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 1, 0, 1)
    assert db.scalars(select(ScrewResult)).one().torque_actual_nm == 12.05


# Validation (decision 3): checks whether a row is technically readable,
# not whether the screw was OK.
# A wrong header rejects the whole file; a bad row rejects only that row.


def test_file_with_changed_header_is_rejected_completely(db, tmp_path):
    path = tmp_path / "bad.csv"
    bad_header = HEADER.replace("torque_actual_nm", "torque_nm")  # e.g. schema changed in a wave
    path.write_text(
        "\r\n".join([bad_header, *ROWS]) + "\r\n", encoding="utf-8-sig", newline=""
    )

    run = import_file(db, path)

    assert run.error == "invalid_header"
    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (0, 0, 0, 0)
    assert db.scalar(select(func.count()).select_from(ScrewResult)) == 0


def test_empty_file_is_rejected_as_invalid_header(db, tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")

    assert import_file(db, path).error == "invalid_header"


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        (ROWS[0].rsplit(";", 1)[0], "field_count"),  # 21 instead of 22 fields
        (ROWS[0].replace("PRODUCT-T001", ""), "missing_value"),
        (ROWS[0].replace("2026-08-03T10:00:00", "03.08.2026 10:00"), "invalid_timestamp"),
        (ROWS[0].replace(";12,05;", ";abc;"), "invalid_number"),
        (ROWS[0].replace(";10;I;", ";11;I;"), "invalid_status"),  # status must be 10 or 00
    ],
)
def test_invalid_row_is_rejected_with_reason(db, tmp_path, row, reason):
    run = import_file(db, write_csv(tmp_path, [row, ROWS[1]]))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 1, 0, 1)
    rejected = db.scalars(select(ImportRejectedRow)).one()
    assert (rejected.source_line, rejected.reason, rejected.raw_line) == (2, reason, row)


# Product consistency (decision 3): a product keeps one variant and timestamp.
# Observed for every product in August, not documented; the first known value wins.
# The carrier is not part of the rule: organisers, 27.11., a carrier can take any product.

# Another screw point of the same product: a new key, so not a duplicate.
OTHER_POINT = ROWS[0].replace("A-FS-8;8;", "A-FS-9;9;")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("FS-TEST-01", "FS-TEST-02"),  # variant
        ("2026-08-03T10:00:00", "2026-08-03T10:00:01"),  # timestamp
    ],
)
def test_product_with_different_context_in_same_file_is_rejected(db, tmp_path, old, new):
    run = import_file(db, write_csv(tmp_path, [ROWS[0], OTHER_POINT.replace(old, new)]))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 1, 0, 1)
    rejected = db.scalars(select(ImportRejectedRow)).one()
    assert (rejected.source_line, rejected.reason) == (3, "product_mismatch")


def test_product_already_stored_with_other_variant_is_rejected(db, tmp_path):
    import_file(db, write_csv(tmp_path, ROWS))
    other = OTHER_POINT.replace("FS-TEST-01", "FS-TEST-02")

    run = import_file(db, write_csv(tmp_path, [other], name="wave.csv"))

    assert (run.rows_inserted, run.rejected) == (0, 1)
    assert db.scalars(select(ImportRejectedRow)).one().reason == "product_mismatch"


def test_product_on_another_carrier_is_accepted(db, tmp_path):
    # Organisers, 27.11.: a carrier can take any product; a product is not always on one carrier.
    other_carrier = OTHER_POINT.replace(";201;", ";202;")

    run = import_file(db, write_csv(tmp_path, [ROWS[0], other_carrier]))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 2, 0, 0)


# Excel files: wave 1 arrived as .xlsx (07_Datenbeschreibung.md says CSV). Excel stores codes
# and measurements as numbers: status 0 instead of "00", station_plc 50 instead of "050".

# The ROWS screw case as Excel stores it (observed in wave 1).
XLSX_ROWS = [
    ["2026-08-03T10:00:00", "test_batch", "PRODUCT-T001", "FS-TEST-01", 201, "A-FS-8", 8, 1,
     50, 50, "Test joint", 10, "I", 1, 10.2, 13.8, 12.05, 0, 10, 200, 47.5, 0],
    ["2026-08-03T10:00:00", "test_batch", "PRODUCT-T001", "FS-TEST-01", 201, "A-FS-8", 8, 2,
     50, 50, "Test joint", 0, "I", 1, 10.2, 13.8, 12.05, 0, 10, 200, 47.5, 0],
]  # fmt: skip


def write_xlsx(folder, rows, name="wave.xlsx"):
    """Write an Excel file like wave 1: one sheet, a header row, values as Excel stores them."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADER.split(";"))
    for row in rows:
        sheet.append(row)
    path = folder / name
    workbook.save(path)
    return path


def test_xlsx_codes_get_their_leading_zeros_back(db, tmp_path):
    run = import_file(db, write_xlsx(tmp_path, XLSX_ROWS))

    assert (run.rows_read, run.rows_inserted, run.rejected) == (2, 2, 0)
    final = db.scalars(select(ScrewResult).where(ScrewResult.status == "00")).one()
    assert (final.station_plc, final.torque_status, final.angle_status) == ("050", "00", "00")
    assert final.fixture_carrier == "201"
    assert final.torque_min_nm == 10.2


def test_xlsx_rows_equal_to_csv_rows_count_as_duplicates(db, tmp_path):
    # The same screw case first as CSV, then as Excel: identical after reading, nothing new.
    import_file(db, write_csv(tmp_path, ROWS))

    run = import_file(db, write_xlsx(tmp_path, XLSX_ROWS))

    assert (run.rows_read, run.rows_inserted, run.duplicates, run.rejected) == (2, 0, 2, 0)


# Data version (e.g. for caches): changes exactly when screw_results gets new rows.


def test_data_version_is_none_before_any_import(db):
    assert data_version(db) is None


def test_data_version_identifies_the_latest_import_with_new_rows(db, tmp_path):
    run = import_file(db, write_csv(tmp_path, ROWS))

    assert data_version(db) == (run.id, run.started_at)


def test_data_version_stays_when_an_import_adds_no_rows(db, tmp_path):
    path = write_csv(tmp_path, ROWS)
    import_file(db, path)
    before = data_version(db)
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")

    import_file(db, path)  # only duplicates
    import_file(db, empty)  # rejected file

    assert data_version(db) == before


def test_data_version_changes_when_new_rows_arrive(db, tmp_path):
    import_file(db, write_csv(tmp_path, ROWS))
    before = data_version(db)
    wave = [row.replace("PRODUCT-T001", "PRODUCT-T002") for row in ROWS]

    import_file(db, write_csv(tmp_path, wave, name="wave.csv"))

    assert data_version(db) != before
