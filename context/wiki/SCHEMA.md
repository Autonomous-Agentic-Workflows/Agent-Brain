# Wiki Schema

Authoritative schema for the Agent-Brain wiki layer. All pages must conform to this document.

---

## 1. Directory layout

```
wiki/
├── raw/         ← verbatim source captures (logs, transcripts, exports)
├── entities/    ← one page per discrete subject (project, person, system)
├── concepts/    ← cross-cutting patterns, mental models, architectural decisions
├── comparisons/ ← side-by-side analyses (A vs B, trade-off matrices)
├── queries/     ← saved investigations / question-driven research pages
├── SCHEMA.md    ← this file
├── index.md     ← sectioned catalog of every page on disk
└── log.md       ← append-only creation / edit ledger
```

---

## 2. Tag taxonomy

Every page must carry at least one tag from this closed set:

| Tag         | Scope                                                            |
|-------------|------------------------------------------------------------------|
| `agents`    | Autonomous agent runtimes, orchestration, crew frameworks        |
| `models`    | LLM models, inference, routing, fine-tuning                     |
| `infra`     | Cloud, networking, CI/CD, hosting, secrets, identity            |
| `recovery`  | BTC/LTC seed recovery, disaster recovery, Sentinel DR           |
| `finance`   | Payments, invoicing, fintech apps, Stripe                       |
| `business`  | Business logic, ops, roadmap, strategy, revenue                 |
| `tools`     | CLIs, SDKs, utilities, developer tooling                        |

Tags are lowercase, single-word. A page may carry multiple tags.

---

## 3. Frontmatter rules

Every markdown page starts with a YAML frontmatter block:

```yaml
---
title: Human-readable Page Title
created: 2026-08-21T22:00:00Z   # ISO-8601 UTC, immutable
updated: 2026-08-21T22:00:00Z   # ISO-8601 UTC, set on every edit
type: entity | concept | comparison | query
tags: [agents, infra]            # one or more from taxonomy
sources:                         # list of source references
  - shared-context.json:projects.<slug>
  - session:2026-08-20
confidence: high | medium | low  # overall evidential confidence
contested: false                 # true if any fact is actively disputed
contradictions: []               # list of contradictions, if any
---
```

| Field           | Type      | Required | Notes                                                         |
|-----------------|-----------|----------|---------------------------------------------------------------|
| `title`         | string    | yes      | Human-readable                                                |
| `created`       | ISO-8601  | yes      | Set once at creation, never changed                           |
| `updated`       | ISO-8601  | yes      | Bumped on every edit                                          |
| `type`          | enum      | yes      | `entity`, `concept`, `comparison`, `query`                    |
| `tags`          | list      | yes      | ≥1 from taxonomy                                              |
| `sources`       | list      | yes      | ≥1 source reference                                           |
| `confidence`    | enum      | yes      | `high` (3+ corroborated), `medium` (2 sources), `low` (1 src) |
| `contested`     | bool      | yes      | Default `false`                                               |
| `contradictions`| list      | yes      | Empty `[]` if none                                            |

---

## 4. Page thresholds

### Entity page

An entity page is warranted when a subject is **mentioned by 2+ independent sources**. Single-mention subjects are noted in the parent concept page or in `index.md` as a stub line until a second source arrives.

### Concept page

A concept page is warranted when a **recurring pattern or architectural decision** spans 2+ entities. Concept pages synthesize; they do not duplicate entity content.

### Comparison page

A comparison page is warranted when a **deliberate trade-off** between 2+ entities must be recorded (e.g., "agent-hub-mr4 vs master-recovery-3 for DR orchestration").

### Query page

A query page is warranted for any **investigation that doesn't resolve to a single entity** — open questions, research threads, gap analyses.

---

## 5. Update policy

1. **Edits bump `updated`** to the current UTC timestamp.
2. **Edits append to `log.md`** with the file path, action, and one-line summary.
3. **Sources are additive** — never remove a source without recording the removal in `log.md` with a justification.
4. **Confidence is re-evaluated** on every edit: if a new source corroborates, bump `low → medium → high`.
5. **`index.md` is regenerated** whenever a page is added, removed, or renamed so the on-disk count always matches.

---

## 6. Contradiction policy

When two sources disagree:

1. Do **not** silently overwrite. Keep both claims in the page body.
2. Set `contested: true`.
3. Add an entry to `contradictions` describing the conflict:
   ```yaml
   contradictions:
     - claim: "X runs on port 8000"
       source_a: shared-context.json:projects.agent-hub-mr4
       claim_b: "X runs on port 18889"
       source_b: raw/agent-hub-log-2026-08-20.md
       status: unresolved
   ```
4. Create a `queries/` page if the contradiction is non-trivial and warrants investigation.
5. When resolved, set `status: resolved`, record the resolution, and flip `contested: false` only if **no** contradictions remain.

---

## 7. Wikilink convention

Internal links use the double-bracket slug convention:

```
See [[agent-hub-mr4]] for the orchestrator details.
Compare [[fence-tool]] and [[finance-cluster]] for Stripe integration patterns.
```

**Rules:**

- The slug is the **filename without extension and without directory**: `[[agent-brain]]` → `entities/agent-brain.md`.
- Slugs are lowercase, hyphenated, globally unique across all directories.
- If a wikilink target does not yet exist, it renders as a red-link placeholder in `index.md` (listed under "Missing links").
- Cross-type links are allowed: an entity can link to a concept and vice versa.