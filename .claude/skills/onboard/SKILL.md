---
name: onboard
description: First Claude Code session of a team member: check the setup, get to know them, create HANDOFF.md. Once per person, before the hackathon.
disable-model-invocation: true
---

# First session of a team member

Follow CLAUDE.md (walk through first, decisions one at a time). Only read and check;
the only file you create is HANDOFF.md at the end.

## 1. Check the setup (read-only)

- `make ps`: db (healthy), backend, frontend running? If not, suggest `make up`.
- `curl -s http://localhost:8000/api/health`: status ok, database true?
- `make test` and `make check`: all green?
- Svelte MCP: call `list-sections`; number of sections, SvelteKit 3 docs present?
  If unavailable: explain how to approve it (`/mcp`).
- Skill `svelte-core-bestpractices` available?
- Read one file in backend/ and one in frontend/; confirm both area CLAUDE.md files loaded.
- `pdftotext -v` (needed for the task PDFs). If missing: `sudo apt install poppler-utils`
  (Linux/WSL) or `brew install poppler` (macOS); the developer installs it.
- `git config user.name`, `git remote -v`, `git status`: identity, remote, clean tree?

## 2. HANDOFF.md and profile

- HANDOFF.md exists: don't overwrite it. Show its "Developer" section and ask only whether it
  is still correct; update it if they say so. If the section is missing, ask the profile
  questions below and add it.
- HANDOFF.md doesn't exist: ask the profile questions, then create it from the template in
  CLAUDE.md with the profile under "Developer". Next steps: on the hackathon day `git pull`
  and read docs/TASK.md; only one person runs /kickoff, which creates it.

Profile questions, in plain language (several team members are students with little or no
programming experience), one short list, answered freely:
- name and role in the team
- experience: how much have you programmed so far (courses, projects, job)? Which of these
  have you used: Python, SQL, JavaScript/TypeScript, Git, Docker?
- explanations: in simple words with every term explained, or short and technical?
- anything Claude should always or never do

## 3. Report

A short table (check → result), the profile in one line, then wait.
