"""Redis cache for the analysis endpoints.

The analysis reads all screw_results on every request, but the data only changes with an import.
So results are cached per endpoint and filter combination; every import event clears the cache
after the alarm evaluation and pre-computes the default views. Without Redis the API computes
directly: the cache only speeds things up and must never break a request.
"""

from datetime import datetime

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app import events
from app.listeners import after_import
from app.models import ImportRun
from app.services import cache
from tests.analysis_data import add_case


class FakeRedis:
    def __init__(self, broken=False):
        self.data: dict[str, str] = {}
        self.broken = broken

    def _check(self):
        if self.broken:
            raise RedisConnectionError("redis down")

    def get(self, key):
        self._check()
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self._check()
        self.data[key] = value

    def scan_iter(self, match):
        self._check()
        prefix = match.rstrip("*")
        return [k for k in list(self.data) if k.startswith(prefix)]

    def delete(self, *keys):
        self._check()
        for key in keys:
            self.data.pop(key, None)


@pytest.fixture
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(cache, "get_client", lambda: fake)
    return fake


def path_of(key: str) -> str:
    """"analysis:<data version>|/api/kpi?..." -> "/api/kpi"."""
    return key.split("|", 1)[1].split("?")[0]


def record_import(db, rows=2):
    """A new data version: an import run that added rows (services/imports.py data_version)."""
    db.add(ImportRun(file_name="wave.xlsx", rows_inserted=rows))
    db.commit()


def test_a_second_request_is_served_from_the_cache(client, db, redis):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    first = client.get("/api/kpi").json()
    # Rows written behind the import's back: same data version, so the cached result stays.
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), attempt_count=2)

    second = client.get("/api/kpi").json()

    assert second == first
    assert second["current"]["n"] == 1


def test_new_data_version_gives_fresh_results_even_without_clearing(client, db, redis):
    # Key = data version + path + filters: after an import with new rows the old entry is never
    # read again, even if the cache was not cleared (e.g. the listener failed).
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    client.get("/api/kpi")
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), attempt_count=2)
    record_import(db)

    assert client.get("/api/kpi").json()["current"]["n"] == 2


def test_different_filters_are_cached_separately(client, db, redis):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-7")
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-8")

    all_points = client.get("/api/kpi").json()["current"]["n"]
    one_point = client.get("/api/kpi", params={"screw_point_id": "A-FS-7"}).json()["current"]["n"]

    assert (all_points, one_point) == (2, 1)
    assert len(redis.data) == 2


def test_without_redis_the_api_computes_directly(client, db, monkeypatch):
    monkeypatch.setattr(cache, "get_client", lambda: FakeRedis(broken=True))
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))

    response = client.get("/api/kpi")

    assert response.status_code == 200
    assert response.json()["current"]["n"] == 1


def test_import_event_clears_the_cache_and_precomputes_the_default_views(client, db, redis):
    events.on_import_finished(after_import)
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    client.get("/api/kpi", params={"screw_point_id": "A-FS-8"})
    stale = set(redis.data)

    events.import_finished(db, ImportRun(id=1, file_name="wave.xlsx", rows_inserted=2))

    assert not stale & set(redis.data)  # old entries are gone
    cached_paths = {path_of(key) for key in redis.data}
    assert {"/api/filters", "/api/kpi", "/api/kpi/timeseries", "/api/kpi/groups", "/api/findings"} <= cached_paths
    # The pre-computed default view is what the API returns.
    assert client.get("/api/kpi").json()["current"]["n"] == 1


def test_import_without_new_rows_keeps_the_cache(client, db, redis):
    events.on_import_finished(after_import)
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    client.get("/api/kpi")
    before = dict(redis.data)

    events.import_finished(db, ImportRun(id=1, file_name="dup.xlsx", rows_inserted=0))

    assert redis.data == before
