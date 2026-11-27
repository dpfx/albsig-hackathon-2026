# Backend: Python, FastAPI, SQLAlchemy, Alembic, pandas

Applies together with the root `CLAUDE.md` (test-driven workflow, collaboration rules).
Everything runs in the `backend` container: `make test`, `docker compose exec backend …`.

## Structure

| Path | Role |
|---|---|
| `app/main.py` | creates the app, registers routers under `/api` |
| `app/routers/<area>.py` | HTTP layer only: take input, call logic, return a schema. Keep it thin. |
| `app/services/<area>.py` | business logic as plain functions (create the folder with the first one); tested directly |
| `app/schemas.py` | Pydantic request/response shapes (they become the OpenAPI spec), incl. `ErrorCode` |
| `app/errors.py` | `api_error(...)`: domain errors with a stable code |
| `app/models.py` | SQLAlchemy tables |
| `app/db.py` | engine, `DbSession` dependency |
| `app/events.py` / `app/listeners.py` | event "import finished" / what runs after it: alarm evaluation, then cache refresh |
| `app/services/cache.py` | Redis cache for the analysis endpoints (`cached(db, path, params, compute)`); key contains the data version, so old data is never served; optional (no Redis = compute directly) |
| `tests/` | pytest: `client` fixture (TestClient on the test database), `db` fixture (session); tables are emptied after each test |

## Conventions

- **Endpoints:** sync `def` (the DB session is synchronous), `response_model=<Schema>`, a docstring
  (it becomes the description in Swagger), `status_code=201` for creates. New router file: register
  it in `app/main.py`.
- **Validation** lives in the schemas (`Field(min_length=…)`, `Literal[…]`); invalid input gets HTTP
  422 automatically (the frontend translates Pydantic's error `type`, never parse `msg`).
- **No user-facing text from the backend.** The frontend owns all UI text (`frontend/messages/`).
  Only exception: e-mail notifications (`app/services/notifications.py`), there is no frontend to
  translate codes.
  - Domain errors: add a code to `ErrorCode`, then
    `raise api_error(404, ErrorCode.X, "<German fallback>", **params)` and list it on the route:
    `responses={404: {"model": ApiError}}`. The frontend needs a text for every code.
  - Analysis results: return structured findings (`{"kind": "trend_rising", "params": {…}}`), not
    sentences; the frontend builds the sentence.
- **Naming:** tables plural snake_case, model classes singular, like Laravel
  (`class ScrewResult` → `__tablename__ = "screw_results"`).
- **Models:** SQLAlchemy 2.x typed style (`Mapped[...]`, `mapped_column`). After a change:
  `make migration m="…"`, **read the generated file**, then `make migrate`. Never edit a migration
  teammates may have applied; add a new one. "Multiple heads": `make migration-merge`.
- **Analysis:** pandas (`pd.read_sql(select(...), db.connection())`) or SQL aggregates
  (`func.percentile_cont(0.5).within_group(col)` for medians). Every result carries n, the period
  and the reference it was compared against.
- **Data files** are mounted at `/data` (host folder `data/`, git-ignored). Never commit real data.
  Imports must be repeatable, detect duplicates, report invalid rows with a reason, and record what
  was imported when.
- **After any API change:** `make types` and commit `frontend/src/lib/api-schema.d.ts`.
- **Dependencies:** ask first, then `docker compose exec backend uv add <pkg>`; commit
  `pyproject.toml` and `uv.lock`.

## Tests

- One behaviour per test, and the name says which: `test_nok_rate_counts_only_first_attempts`.
- Small datasets whose expected numbers can be checked by hand; write the expected values out.
- Arrange data through the API (`client.post`) or the `db` fixture; assert on API responses for
  endpoints, on return values for services.
- Pattern: `tests/test_examples.py`.

## Looking things up

Installed versions are newer than most training data: FastAPI 0.165, SQLAlchemy 2.1, Pydantic 2.14,
pandas 3.1. When unsure, check the installed code
(`docker compose exec backend python -c "import inspect, sqlalchemy; …"`) or the docs:

- Pydantic: <https://docs.pydantic.dev/latest/llms.txt>
- SQLAlchemy: <https://docs.sqlalchemy.org/llms.txt>
- FastAPI: <https://fastapi.tiangolo.com> (no llms.txt)
