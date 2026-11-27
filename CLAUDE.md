# CLAUDE.md

Team project for the nemetris *Advanced Programming* hackathon: in 8 hours, build an analysis and
monitoring web app for industrial screw-process data (torque, angle, attempts, OK/NOK per screw
position, product variant and workpiece carrier). The final task and real data arrive at kickoff;
more data arrives during the day. It ends with a live demo and a technical interview, where **every
team member must be able to explain the code**.

Area rules: `backend/CLAUDE.md` and `frontend/CLAUDE.md` (loaded automatically when working there).
Reference: `DESIGN_GUIDELINE_Studenten_V1_1.md` (binding UI rules), `AI_USAGE.md` (graded AI log),
`README.md` (setup and commands). The task slides (`Firmenvorstellung_…pdf`) are git-ignored and may be missing.

## HANDOFF.md: memory between sessions

`HANDOFF.md` in the repo root is git-ignored: each developer has their own.

- **At session start:** read it if it exists and summarise in two or three lines where we stand.
  If `docs/TASK.md` exists, read it too: the team's shared understanding of the task (created
  with `/kickoff`, updated during the day). It wins over your own reading of the task documents.
- **Update it** after every completed step, before the session ends, and when the developer stops.
- Keep it short and current: overwrite outdated content, don't append a log. Use this structure:

```markdown
# HANDOFF
Updated: <date time> · Branch: <branch> · Last commit: <hash> <subject>
## Developer       who I work with: role in the team, background, preferences
## Goal            what we're working towards and why
## Done            finished steps and decisions (with the reason)
## Current state   what works, what's broken or half-done, uncommitted changes
## Next steps      ordered, concrete
## Open questions  decisions waiting for the developer
```

- No secrets, passwords or real production data in it.

## Working with the developer

- **Walk through first.** Before changing files, say what you'll change and why, and wait for the
  developer's go. Read-only inspection to answer a question is fine.
- **Explain at the developer's level** (profile in HANDOFF.md under "Developer"). For people
  new to programming: explain every change in plain words (what, why, how it fits in),
  explain technical terms the first time they come up, and make sure they could explain the
  code in the interview themselves.
- **Decisions one at a time.** When several tasks, questions or decisions are open, first list them
  all, one sentence each, so the developer sees the whole picture. Then walk through them one by
  one: present the first, wait for the answer, then the next. Never ask about several at once.
- **Small, reviewable steps.** One feature at a time. After each change: what changed, why, and how
  it was verified. Prefer plain, obvious code over clever abstractions; the team has to defend it.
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
- **Language:** code, comments and identifiers in English; text shown to users in German, in
  `frontend/messages/de.json` (never hardcoded, never from the backend).

## Workflow: test-driven (backend)

Every backend change with behaviour (import, validation, calculations, KPIs, alarms, endpoints):

1. **Red:** write the test first in `backend/tests/`, run `make test`, and show it fails for the
   expected reason.
2. **Green:** write the simplest code that makes it pass; `make test`.
3. **Refactor:** clean up while the tests stay green; `make test`.

Expected values in tests come from the task, the data description or a hand calculation, never
from the code's own output. The frontend has no test runner on purpose (it holds no logic): verify
it with `make check` and in the browser.

## Architecture (mandatory per the brief)

```
SvelteKit frontend ──HTTP/JSON──► FastAPI backend ──► PostgreSQL
```

- **All business logic lives in the Python backend:** import, validation, KPIs, change detection,
  alarms. The frontend only displays results and passes filter parameters to the API.
- All data goes through the database; never read CSV files in the frontend.
- Redis is only a cache for analysis results (cleared on every import, rebuilt from PostgreSQL), never
  a data store; without Redis the backend computes directly.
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

## Done means

New behaviour has a test that was written first · `make test` and `make check` pass · `make types`
was run if the API changed · new migrations were read · the feature was tried in the browser ·
`AI_USAGE.md` line added if AI did substantial work · `HANDOFF.md` updated.
