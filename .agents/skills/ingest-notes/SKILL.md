---
name: ingest-notes
description: Extract proposed module decisions, revisions, and open questions from HR transcripts or discussion notes.
---

# Workflow: Transcript and notes ingestion

When invoked on a file under `discussions/`:

1. Read `specs/SPEC.md`, `specs/OPEN_QUESTIONS.md`, and all module specs to
   avoid duplicating or contradicting existing contracts.
2. Classify findings as:
   - Global invariants for `specs/SPEC.md`.
   - New module decisions (`D-XX`, `r1`, `[Active]`) or revisions to an
     existing decision (preserve the prior revision as `[Superseded]`, append
     `rN` as `[Active]`, and include a reason and acceptance criteria). All
     spec text must be written in simple, clear, and developer-friendly
     language.
   - Open questions in `specs/OPEN_QUESTIONS.md`, marked blocking only when
     implementation cannot safely proceed without an answer. Non-blocking
     questions require a documented default assumption.
   - Answers to existing questions, promoted into the relevant module spec in
     simple, developer-friendly terms.
3. Present a concise proposal grouped by target file. Do not edit specs or move
   the source transcript until the user explicitly approves the proposal.
4. After approval, update the specs using simple, developer-friendly language
   and archive the processed source under `discussions/processed/`.
