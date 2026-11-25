# CLAUDE.md

Team project for the nemetris *Advanced Programming* hackathon: in 8 hours, build an analysis and
monitoring web app for industrial screw-process data (torque, angle, attempts, OK/NOK per screw
position, product variant and workpiece carrier). The final task and real data arrive at kickoff;
more data arrives during the day. It ends with a live demo and a technical interview, where **every
team member must be able to explain the code**.

Reference: `DESIGN_GUIDELINE_Studenten_V1_1.md` (binding UI rules), `AI_USAGE.md` (graded AI log),
`README.md` (setup and commands). The task slides (`Firmenvorstellung_…pdf`) are git-ignored and may be missing.

## Working with the developer

- **Small, reviewable steps.** One feature at a time. Before larger changes (new tables, new
  dependencies, restructuring) say what you plan and why, and wait for agreement.
- **Explain, don't just produce.** After each change: what changed, why, and how you verified it.
  Prefer plain, obvious code over clever abstractions; the team has to defend it in the interview.
- **Never invent domain facts.** KPI definitions (FTTQ, rework rate, NOK rate), column meanings,
  tolerances and alarm thresholds come from the task and data description. If unclear, ask.
  State assumptions explicitly in code comments and in your reply.
- **Analysis honesty** (from the brief): separate observation from interpretation; correlation is a
  hint, not a cause; a value within technical limits can still show a process change; always show
  sample size (n), period and the reference used; compare groups by rates, not raw counts.
- **AI log.** After a substantial AI-assisted task, add one line to the table in `AI_USAGE.md`
  (category, purpose, what was adopted, what was changed or rejected). Leave the column
  *Menschliche Prüfung* empty: only a human may fill it. Keep the file to one page.
- **Ask first** before: committing or pushing, `make reset-db`, `docker compose down -v`, editing or
  deleting migrations that may already be on teammates' machines, adding dependencies.
- **Time box.** It's an 8-hour event: choose the simplest thing that works and point out scope creep.

## Architecture (mandatory per the brief)

```
SvelteKit frontend ──HTTP/JSON──► FastAPI backend ──► PostgreSQL
```

- **All business logic lives in the Python backend:** import, validation, KPIs, change detection,
  alarms. The frontend only displays results and passes filter parameters to the API.
- All data goes through the database; never read CSV files in the frontend.
- Every endpoint is documented in OpenAPI (automatic via `response_model` schemas and docstrings).

## Running things

Everything runs in Docker. Never run the app's Python or npm commands directly on the host.

| Command | Does |
|---|---|
| `make up` / `make down` / `make logs` | start / stop / follow logs |
| `make test` | backend tests (pytest, separate test database) |
| `make check` / `make format` | frontend type check / formatting |
| `make types` | regenerate frontend API types from the running backend |
| `make migration m="…"` / `make migrate` | create migration from models / apply |
| `make psql` | SQL shell |
| `docker compose exec backend …` | any other backend command (`uv add <pkg>`, `alembic …`) |
| `docker compose exec frontend …` | any other frontend command (`npm install <pkg>`) |

URLs: app <http://localhost:5173>, Swagger <http://localhost:8000/api/docs>, health `/api/health`.

## Backend (`backend/`)

- **Endpoint:** a function in `app/routers/<area>.py` taking `db: DbSession`, declared with
  `response_model=<Schema>`. Schemas go in `app/schemas.py`. A new router gets registered in
  `app/main.py` (all routes are under `/api`). Use sync `def`, not `async def`: the DB session is synchronous.
- **Models:** SQLAlchemy 2.x typed style (`Mapped[...]`, `mapped_column`) in `app/models.py`.
  After changing them: `make migration m="…"`, **read the generated file**, then `make migrate`.
  Never edit a migration teammates may have applied; add a new one. "Multiple heads": `make migration-merge`.
- **Analysis:** pandas (`pd.read_sql(select(...), db.connection())`) or SQL aggregates
  (`func.percentile_cont(0.5).within_group(col)` for medians). Return numbers together with n.
- **Tests:** `tests/` with the `client` fixture (FastAPI TestClient on the test database; tables are
  emptied after each test). Write tests for calculations and validation; see `tests/test_examples.py`.
- **Data files** are mounted at `/data` (host folder `data/`, git-ignored). Never commit real data.
- Imports must handle new data waves in a controlled way: repeatable, duplicates detected,
  invalid rows reported, and it's visible what was imported when.

## Frontend (`frontend/`)

SvelteKit 3, Svelte 5, Tailwind 4, Vite 8. **These are newer than most tutorials and training data.**
If unsure about an API, check the installed types (`node_modules/@sveltejs/kit/types/index.d.ts`,
`node_modules/svelte/types/index.d.ts`) instead of guessing. Key differences:

- No `svelte.config.js`: Kit config lives in `vite.config.ts` (`sveltekit({ adapter, … })`).
- Imports from `src/lib` use `#lib/...` **with file extension**: `#lib/api.ts`,
  `#lib/components/HealthStatus.svelte`. Not `$lib`.
- Runes only: `$state`, `$derived`, `$props`, `$effect`; `{@render children()}`; event attributes
  like `onclick` / `onsubmit` (not `on:click`).
- `$app/state` (`page`, `navigating`), not `$app/stores`.
- Internal links: `resolve('/route')` from `$app/paths`. Links to backend URLs (e.g. `/api/docs`)
  need `rel="external"`.
- Tailwind 4: no `tailwind.config.js`; theme values via `@theme { … }` in `src/routes/layout.css`.

Patterns (see `src/routes/examples/`):

- Single-page app (`ssr = false` in `src/routes/+layout.ts`).
- Layout: `src/routes/+layout.svelte` = app bar + sidebar navigation (add new pages to its
  `navigation` list; technical pages like the API docs go in `systemNavigation`). Page routes must
  not start with `/api/`: that prefix is forwarded to the backend. Every page wraps its content in `<PageShell title="…" context="…">` from
  `#lib/components/PageShell.svelte`, with optional `{#snippet filters()}` (filter bar) and
  `{#snippet detail()}` (right panel). It sets the browser tab title, so pages need no `<svelte:head>`.
- Load data in `+page.ts` → `load({ fetch })` with `api.GET('/api/…', { fetch })`; the page receives it as `data`.
- After a POST/PUT/DELETE call `invalidateAll()` so the load functions run again.
- `src/lib/api-schema.d.ts` is generated: never edit it. After backend API changes run
  `make types` and commit it.
- After frontend changes run `make check` and `make format`.

## UI rules (summary; the guideline file is binding)

Light theme; compact, data-dense desktop UI. Orange `#F6A900` is accent/branding only (never a
warning colour) and always gets dark text `#21282E`. Status colours have fixed meanings
(info `#0063B0`, warning `#FFCE0A`, ok `#6DAA2D`, critical `#DF0029`), and status is never shown by
colour alone: add text or a symbol. Numbers right-aligned, `tabular-nums`, consistent decimals,
German formatting (`1.258`, `97,66 %`). Every KPI shows label, value, unit, period, n and reference.
Charts need title, axis labels, units, period and n. Provide loading, empty and error states. No
external font CDN at runtime (self-host Inter). User-facing text in German; code, comments and
identifiers in English.

## Done means

`make test` and `make check` pass · `make types` was run if the API changed · new migrations were
read · the feature was tried in the browser · `AI_USAGE.md` line added if AI did substantial work.
