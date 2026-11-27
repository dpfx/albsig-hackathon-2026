"""Import API (decision 4, option B): import files from the data folder and read the history.

The data folder is replaced by a temporary folder, the same way conftest.py swaps the database.
"""

import pytest

from app.config import get_data_dir
from app.main import app
from tests.test_imports import HEADER, ROWS, XLSX_ROWS, write_csv, write_xlsx


@pytest.fixture
def data_dir(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    app.dependency_overrides[get_data_dir] = lambda: folder
    yield folder
    app.dependency_overrides.pop(get_data_dir, None)


def test_post_import_returns_run_with_counters(client, data_dir):
    write_csv(data_dir, ROWS, name="a.csv")

    response = client.post("/api/imports", json={"file_name": "a.csv"})

    assert response.status_code == 201
    run = response.json()
    assert run["file_name"] == "a.csv"
    assert (run["rows_read"], run["rows_inserted"], run["duplicates"], run["rejected"]) == (
        2,
        2,
        0,
        0,
    )
    assert run["error"] is None


def test_post_import_with_invalid_header_returns_run_with_error(client, data_dir):
    # The run is created either way and belongs in the history, so 201 with `error` set.
    path = data_dir / "bad.csv"
    bad_header = HEADER.replace("torque_actual_nm", "torque_nm")
    path.write_text("\r\n".join([bad_header, *ROWS]) + "\r\n", encoding="utf-8-sig", newline="")

    response = client.post("/api/imports", json={"file_name": "bad.csv"})

    assert response.status_code == 201
    assert response.json()["error"] == "invalid_header"


def test_post_import_of_unknown_file_returns_404(client, data_dir):
    response = client.post("/api/imports", json={"file_name": "missing.csv"})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "import_file_not_found"


@pytest.mark.parametrize("file_name", ["../secret.csv", "sub/a.csv", "/etc/passwd"])
def test_post_import_rejects_paths_outside_data_dir(client, data_dir, file_name):
    # The targets exist, so a 404 proves the guard, not just a missing file.
    write_csv(data_dir.parent, ROWS, name="secret.csv")
    (data_dir / "sub").mkdir()
    write_csv(data_dir / "sub", ROWS, name="a.csv")

    response = client.post("/api/imports", json={"file_name": file_name})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "import_file_not_found"
    assert client.get("/api/imports").json() == []  # nothing was imported


def test_data_files_lists_csv_files_with_import_state(client, data_dir):
    write_csv(data_dir, ROWS, name="a.csv")
    write_csv(data_dir, ROWS, name="b.csv")
    (data_dir / "notes.txt").write_text("not a csv")
    client.post("/api/imports", json={"file_name": "a.csv"})

    files = client.get("/api/imports/files").json()

    assert [(f["file_name"], f["imported"]) for f in files] == [("a.csv", True), ("b.csv", False)]
    assert files[0]["size_bytes"] == (data_dir / "a.csv").stat().st_size


def test_import_history_lists_runs_newest_first(client, data_dir):
    write_csv(data_dir, ROWS, name="a.csv")
    client.post("/api/imports", json={"file_name": "a.csv"})
    client.post("/api/imports", json={"file_name": "a.csv"})

    runs = client.get("/api/imports").json()

    assert [(r["rows_inserted"], r["duplicates"]) for r in runs] == [(0, 2), (2, 0)]


def test_rejected_rows_of_a_run_are_listed_by_line(client, data_dir):
    bad_number = ROWS[0].replace(";12,05;", ";abc;")
    bad_status = ROWS[0].replace(";10;I;", ";11;I;")
    write_csv(data_dir, [bad_number, ROWS[1], bad_status], name="a.csv")
    run = client.post("/api/imports", json={"file_name": "a.csv"}).json()

    rejected = client.get(f"/api/imports/{run['id']}/rejected").json()

    assert rejected == [
        {"source_line": 2, "reason": "invalid_number", "raw_line": bad_number},
        {"source_line": 4, "reason": "invalid_status", "raw_line": bad_status},
    ]


def test_rejected_rows_of_unknown_run_returns_404(client, data_dir):
    response = client.get("/api/imports/999/rejected")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "import_run_not_found"


def test_xlsx_files_are_listed_and_imported(client, data_dir):
    write_xlsx(data_dir, XLSX_ROWS, name="wave.xlsx")

    files = client.get("/api/imports/files").json()
    response = client.post("/api/imports", json={"file_name": "wave.xlsx"})

    assert [f["file_name"] for f in files] == ["wave.xlsx"]
    assert response.status_code == 201
    assert response.json()["rows_inserted"] == 2
