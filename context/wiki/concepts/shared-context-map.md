---
title: Shared Context Map Pattern
created: 2026-08-21T22:10:12Z
updated: 2026-08-21T22:10:12Z
type: concept
tags: [agents, infra, business]
sources:
  - shared-context.json
  - contextmap.py
  - SCHEMA.md
confidence: high
contested: false
contradictions: []
---
# Shared Context Map Pattern

## What it is

A single canonical JSON store (`shared-context.json`) that every agent in the fleet reads and writes through a locking CLI (`contextmap.py`). It is the **shared memory layer** for the ecosystem — projects, facts, and pending items all live in one file.

## Why it exists

Before this pattern, each agent kept its own state in silos (per-project READMEs, ad-hoc JSON, Discord threads). Decisions and completions were lost. The shared map ensures:

1. **One source of truth** — `shared-context.json` is authoritative; everything else is a view.
2. **Atomic writes** — `contextmap.py` uses file locks + temp-file-replace so concurrent agents never corrupt the map.
3. **Merge semantics** — `contextmap.py merge` resolves per-project conflicts by newest `updated_at` timestamp.
4. **Audit trail** — every `set`/`append` bumps the project's `updated_at`, giving a cheap timeline without a full event log.

## The wiki layer on top

This wiki (`context/wiki/`) is the **narrative layer** above the raw JSON. Where `shared-context.json` is machine-first, the wiki is human-first:

| Layer                | Store                  | Consumer      |
|----------------------|------------------------|---------------|
| Raw context          | `shared-context.json`  | Agents (CLI)  |
| Narrative wiki       | `context/wiki/`        | Humans + LLMs |

Each entity page in `entities/` corresponds to a project in `shared-context.json:projects.*`. The wiki adds frontmatter, cross-linking, contradiction tracking, and confidence ratings that the raw JSON cannot express.

## Canonical home

The shared context map lives canonically in [[agent-brain]] — that project is the designated home of the map (decided 2026-08-20). The orchestrator that consumes the map most actively is [[agent-hub-mr4]], which has a pending next-step to "consume shared context map on agent start."

## Key relationships

- [[agent-brain]] — canonical home of `shared-context.json` and `contextmap.py`
- [[agent-hub-mr4]] — primary consumer; pending: read map on agent start
- [[fence-tool]] — first project to route events through [[reflexbus]] into the map
- [[master-recovery-3]] — pending: "report results into shared map"
- [[reflexbus]] — event bus that feeds project state changes into the map
