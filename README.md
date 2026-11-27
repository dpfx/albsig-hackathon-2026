# Hackathon Project

Our team's project for the nemetris *Advanced Programming* hackathon: a three-layer application
(required by the brief) running in Docker. This repo is the **starting point**: working
infrastructure plus one example per layer, no business logic yet.

```
Browser ──► frontend  :5173   SvelteKit + TypeScript + Tailwind (single-page app, hot reload)
               │  /api/* is forwarded
               ▼
            backend   :8000   Python + FastAPI + pandas (auto-reload)
               │
               ▼
            db        :5432   PostgreSQL 18 (data kept in a Docker volume)
```

## Quick start

You need **Docker** (Docker Desktop on macOS/Windows), **git**, ideally **make**, and
**poppler-utils** so Claude Code can read the task PDFs (`sudo apt install poppler-utils`,
macOS: `brew install poppler`).
On Windows, clone the repo **inside WSL2** (e.g. `~/projects`), not on `C:\`, or hot reload won't work.

```bash
git clone <repo-url> && cd <repo-folder>
make up        # creates .env on the first run; the first start takes a few minutes
```

Credentials and ports are in `.env` (created from [.env.example](.env.example), git-ignored).
All ports only listen on `127.0.0.1`, so nobody else on the network can reach them.

- App: <http://localhost:5173>
- API docs (Swagger): inside the app under *System → API-Dokumentation*, or directly at <http://localhost:8000/api/docs>
- Mails (Mailpit, catches the alarm e-mails locally): <http://localhost:8025>
- Health check: <http://localhost:8000/api/health>
- Database: `localhost:5432`, credentials from `.env` (default user/password/db `app`), e.g. for DBeaver, TablePlus, DataGrip

`make help` lists all commands. No `make`? Install it (`sudo apt install make`) or run the
`docker compose ...` lines from the [Makefile](Makefile) directly.

> **Before hackathon day:** run `make up` once at home so all images and packages are downloaded.
> Don't rely on the venue Wi-Fi.

## The examples: one of each pattern

Everything marked `EXAMPLE` exists to show how things work here. Copy the pattern, then delete the example.

| Layer | File | Shows |
|---|---|---|
| Database | `backend/app/models.py` → `Example` | a table as a Python class |
| | `backend/migrations/versions/…_create_example_table.py` | a migration generated from the model |
| Backend | `backend/app/schemas.py` → `ExampleCreate`, `ExampleOut` | request validation and response shape |
| | `backend/app/routers/examples.py` | list, create, delete with a documented 404, and a calculation with pandas |
| | `backend/tests/test_examples.py` | API tests against a separate test database |
| Frontend | `frontend/src/routes/examples/+page.ts` | loading data from the API before a page renders |
| | `frontend/src/routes/examples/+page.svelte` | showing data, sending a form, handling validation errors, deleting with confirmation |
| | `frontend/src/lib/components/HealthStatus.svelte` | a reusable component with props |

Infrastructure that stays: `/api/health` (backend + database + migration status), Swagger,
the typed API client (`frontend/src/lib/api.ts`), the page layout, the UI texts
(`frontend/messages/de.json`), error codes (`backend/app/errors.py` → `frontend/src/lib/errors.ts`),
the test setup, and the Docker setup.

## Page layout

Neutral structure following the design guideline §6. The nemetris look (colours, font) is added
on the hackathon day, since implementing the guideline is part of the task.

```
┌──────────────────────────────────────────────────────────────┐
│ App bar (+layout.svelte)                       health status │
├────────────┬─────────────────────────────────────────────────┤
│ Navigation │ title · context line          (PageShell)       │
│ (+layout)  ├─────────────────────────────────────────────────┤
│            │ filter bar               (optional: `filters`)  │
│            ├───────────────────────────────┬─────────────────┤
│            │ main content                  │ detail panel    │
│            │                               │ (opt.: `detail`)│
└────────────┴───────────────────────────────┴─────────────────┘
```

Every page wraps its content in `PageShell` (`frontend/src/lib/components/PageShell.svelte`):

```svelte
<PageShell title="Alarme" context="15.–20.09. · 1.258 Schraubfälle">
  {#snippet filters()} … {/snippet}
  … main content …
  {#snippet detail()} … {/snippet}
</PageShell>
```

`src/routes/examples/+page.svelte` uses all regions.

## Working with the Docker setup

Everything runs in three containers; your machine only needs Docker, git and make. If you know
Laravel Sail, it's the same idea: `sail artisan …` becomes `docker compose exec backend …`.

| Container | Runs | Your files |
|---|---|---|
| `db` | PostgreSQL 18 | none; the data lives in the Docker volume `pgdata` and survives `make down` |
| `backend` | FastAPI, reloads on every save | `backend/` is mounted at `/app`, `data/` at `/data` |
| `frontend` | Vite dev server, hot reload in the browser | `frontend/` is mounted at `/app`; `node_modules` lives in its own volume |

- **Edit on your machine, run in the container.** Your editor changes the files; the containers see
  them immediately. Run project commands with `make …` or `docker compose exec backend|frontend …`,
  never directly on the host (the only exception is the optional [editor setup](#editor-setup-autocompletion)).
- **Each start brings a container up to date:** the backend runs `uv sync` and `alembic upgrade head`,
  the frontend runs `npm install`. That's why `make restart` fixes most problems after a pull.
- `make ps` shows whether the containers are running, `make logs` what they're doing.

**After `git pull`:**

| What changed | Do |
|---|---|
| Only code | Nothing: hot reload picks it up. |
| `uv.lock`, `package-lock.json` or `backend/migrations/` | `make restart` (installs packages, applies migrations) |
| A `Dockerfile` or `compose.yaml` | `make up` (rebuilds the images) |

**UI libraries:** bits-ui (accessible components) and ECharts (charts) were tested with this setup
but are not installed. Install commands and pitfalls are in
[frontend/CLAUDE.md](frontend/CLAUDE.md#if-needed-tested-not-installed-yet); adding one is a team decision.

## Everyday tasks

| Task | How |
|---|---|
| **New API endpoint** | Add a function in `backend/app/routers/…` with schemas from `schemas.py` (new router file: register it in `main.py`), then `make types`. The frontend now knows the URL and types: `api.GET('/api/…', { fetch })`. |
| **Change the database** | Edit `backend/app/models.py`, then `make migration m="what changed"`. **Read the generated file** in `migrations/versions/` before committing. Migrations apply automatically when the backend starts, or run `make migrate`. |
| **New page** | Create `frontend/src/routes/<name>/+page.svelte` wrapped in `<PageShell title="…">`, load data in `+page.ts`, add one line to the `navigation` list in `src/routes/+layout.svelte`. |
| **UI text** | Add a key to `frontend/messages/de.json`, use it as `{m.key()}` (`import { m } from '#lib/paraglide/messages.js'`). Never hardcode text; `make check` catches missing keys. Details: [frontend/CLAUDE.md](frontend/CLAUDE.md#ui-texts-paraglide). |
| **Domain error** | Backend: add a code to `ErrorCode` in `schemas.py`, `raise api_error(404, ErrorCode.X, "…")`, `responses={404: {"model": ApiError}}`. Then `make types` and add its text in `frontend/src/lib/errors.ts` + `de.json` (`make check` reminds you). |
| **Add a package** | `docker compose exec backend uv add <pkg>` or `docker compose exec frontend npm install <pkg>`. Commit the lock file. Teammates run `make restart`; packages are installed on start. |
| **Data files** | Put them in `data/`; the backend sees them at `/data`. The folder is git-ignored. |
| **Tests / checks** | `make test` (backend) · `make check` (frontend types) · `make format` (frontend style) |
| **SQL shell** | `make psql` |

## Team rules

- **Business logic belongs in the Python backend.** The frontend only displays results. This is a
  requirement of the brief.
- **Migrations:** if two people create migrations in parallel, Alembic reports *multiple heads*.
  Pull before creating a migration; if it happens anyway, run `make migration-merge`. It's easiest
  if one person owns `models.py`.
- **After changing an endpoint**, run `make types` and commit `frontend/src/lib/api-schema.d.ts`.
- **Never commit the real data.** `data/` is git-ignored.
- **Log AI usage as you go** in [AI_USAGE.md](AI_USAGE.md). It's a required deliverable.
- **Working with Claude Code:** the rules are in [CLAUDE.md](CLAUDE.md), [backend/CLAUDE.md](backend/CLAUDE.md)
  and [frontend/CLAUDE.md](frontend/CLAUDE.md) (backend test-first). The official Svelte skill is in
  `.claude/skills/`, and the Svelte MCP server is configured in `.mcp.json`: Claude Code asks once
  whether to allow it. Claude keeps your personal session state in `HANDOFF.md` (git-ignored).
  **First session on your machine:** run `/onboard` (checks the setup, asks about you, creates
  your HANDOFF.md). **Hackathon day:** one person runs `/kickoff`, which writes the shared
  `docs/TASK.md`; everyone else pulls it.
- The design rules are in [DESIGN_GUIDELINE_Studenten_V1_1.md](DESIGN_GUIDELINE_Studenten_V1_1.md).
  Implementing them is part of the hackathon task.

## Editor setup (autocompletion)

The code runs in Docker, so your editor doesn't see the installed packages. For autocompletion,
install them locally too: `cd frontend && npm install`, and for Python
[install uv](https://docs.astral.sh/uv/getting-started/installation/) and run `cd backend && uv sync`.
VS Code then picks up `backend/.venv` and suggests the recommended extensions.

## Production build

`make prod` serves the built frontend via nginx at <http://localhost:8080>, with the backend
running without auto-reload. Run `make prod-down`, then `make up`, to return to development.

## Troubleshooting

| Problem | Fix |
|---|---|
| `port is already allocated` | Change the port in `.env` (e.g. `DB_PORT=5433`), then `make up`. |
| `password authentication failed` after editing `.env` | Credentials only apply to a new database: `docker compose down -v` (**deletes all data**), then `make up`. |
| `required variable POSTGRES_USER is missing` | There's no `.env`: run `make up`, or `cp .env.example .env`. |
| Code changes don't reload | Is the repo inside WSL (not on `C:\`)? Otherwise set `WATCH_POLLING=true` in `.env`. |
| Package missing after `git pull` | `make restart`, or `make build && make up`. |
| Backend keeps restarting | `docker compose logs backend`. Usually a failing migration or an import error in Python. |
| Permission denied in a container (Linux), e.g. `EACCES` from npm on start | Containers run as `HOST_UID`/`HOST_GID` from `.env` (default 1000). If they differ from `id -u`/`id -g`, fix them in `.env`, then `make down && docker volume rm ap-hackathon_frontend_node_modules && make up`. |
| Start completely fresh | `docker compose down -v` (**deletes all database data**), then `make up`. |
