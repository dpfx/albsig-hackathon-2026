"""EXAMPLE tests: call the API like the frontend does and check the responses."""


def test_health_reports_database_connection(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["database"] is True


def test_created_example_appears_in_list(client):
    created = client.post("/api/examples", json={"name": "first", "value": 1.5})

    assert created.status_code == 201
    assert [e["name"] for e in client.get("/api/examples").json()] == ["first"]


def test_invalid_example_is_rejected(client):
    response = client.post("/api/examples", json={"name": "", "value": "not a number"})

    assert response.status_code == 422
    assert {error["loc"][-1] for error in response.json()["detail"]} == {"name", "value"}


def test_summary_calculates_median(client):
    for value in (1, 2, 10):
        client.post("/api/examples", json={"name": f"value {value}", "value": value})

    summary = client.get("/api/examples/summary").json()

    assert summary == {"count": 3, "mean": 13 / 3, "median": 2.0}


def test_summary_of_no_examples(client):
    assert client.get("/api/examples/summary").json() == {"count": 0, "mean": None, "median": None}


def test_deleted_example_disappears_from_list(client):
    client.post("/api/examples", json={"name": "keep", "value": 1})
    remove = client.post("/api/examples", json={"name": "remove", "value": 2}).json()

    response = client.delete(f"/api/examples/{remove['id']}")

    assert response.status_code == 204
    assert [e["name"] for e in client.get("/api/examples").json()] == ["keep"]


def test_deleting_unknown_example_returns_404(client):
    response = client.delete("/api/examples/999")

    # Check the body too: without a DELETE route FastAPI already answers 404 "Not Found".
    # Domain errors carry a stable code (the frontend translates it), its parameters and a
    # German fallback message for Swagger and logs.
    assert response.status_code == 404
    assert response.json() == {
        "detail": {
            "code": "example_not_found",
            "params": {"example_id": 999},
            "message": "Beispiel nicht gefunden.",
        }
    }
