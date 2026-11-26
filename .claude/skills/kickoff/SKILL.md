---
name: kickoff
description: Hackathon day: turn the task, data description and guideline into the team's shared docs/TASK.md and a plan. ONE team member only.
disable-model-invocation: true
---

# Hackathon kickoff: one shared understanding of the task

Only one team member runs this; everyone else works from docs/TASK.md.

## 0. Does a version exist already?

`git pull`. If docs/TASK.md exists: do NOT create a new one. Read it, summarise it in a
few lines and offer a second-reader check: compare it with the original documents and
list discrepancies with page numbers as suggestions. Stop there.

## 1. Find the material

Ask where the task, data description, design guideline and data are. Data goes into
data/ (git-ignored); PDFs stay out of git. Read PDFs with `pdftotext -layout <file> -`.

## 2. Read, don't interpret

Read all documents completely. Look at the data read-only in the backend container
(columns, rows, period, value ranges, obvious quality problems). Import nothing yet.

## 3. Write docs/TASK.md (German)

- Quellen: files, version/date
- Anforderungen: Muss / Soll / Optional, each with source (file, page/section)
- KPI-Definitionen: word for word, with source
- Daten: columns, meaning, units, tolerances, alarm thresholds, only as stated;
  findings from the data marked "Beobachtung"
- Abgabe und Ablauf: deliverables, schedule, grading criteria
- Offene Fragen: anything unclear, for the organisers. Never fill gaps with assumptions.
- Plan (Vorschlag): MVP in priority order, work split for the team, risks

A summary with sources, not a copy of the documents.

## 4. Stop

Show the summary and the open questions. No code. Commit and push docs/TASK.md only
after the team agrees (ask first, as always).
