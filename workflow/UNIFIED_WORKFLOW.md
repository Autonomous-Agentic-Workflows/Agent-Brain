# Unified Agentic Workflow

This document is the operating contract for the cross-repo, cross-device, cross-provider
autonomous workflow it wires together. The machine-readable source of truth is
[`workflow/manifest.json`](../workflow/manifest.json). Legacy shared-context history stays in
[`context/shared-context.json`](../context/shared-context.json) and the legacy snapshot note in
[`README.md`](../README.md) still applies: the canonical consolidated brain is the Origin
checkout; this hub is the coordination layer agents talk through.

## Canonical order (unchanged from MasterRecovery3 SSOT)

1. Current user request.
2. `docs/SESSION_SOURCE_OF_TRUTH.md` in `local-recovery`.
3. `workflow/manifest.json` (this hub).
4. Agent command files and runtime-specific instructions.
5. Sanitized inherited reports.
6. Recovered or imported archives.

## Cross-provider context wiring

The manifest registers every provider with its status and the repos/devices it touches:

| Provider | Carries | Status |
|---|---|---|
| GitHub `Autonomous-Agentic-Workflows` | code, audits coordination, site source, CI | active |
| Linear (`orchestr8a`, ORC-*) | remediation tickets referenced by repo docs | referenced as docs; workspace not connected in this session |
| Google Workspace | business SaaS features, doc mirrors | connector-available |
| Google Cloud (Firebase, Cloud Run, Gemini) | app hosting, business API, inference | configured per project |
| Stripe | payments (Numera2), webhook receiver (Agent-Brain) | payment link active |
| HuggingFace | JARVIS expert model execution | token via env only |
| Google Drive | MasterRecovery3 doc mirror | mirror protocol pending connector authorization |

Drive mirror protocol is defined in `local-recovery/docs/SESSION_SOURCE_OF_TRUTH.md` and must
stay followed exactly once authorization is available.

## Agent communication contract

The bus is the filesystem queue `agent_messages/` in the fleet home repo (`local-recovery`),
as used by `scripts/orchestrators/gemini_orchestrator.py`, `scripts/managers/*.py`,
`scripts/worker_agent.py`, and `scripts/fleet_launcher.py`.

TaskPacket payload (JSON):

```json
{
  "message_id": "uuid",
  "created_utc": "2026-12-08T00:00:00Z",
  "from_agent": "gemini_orchestrator",
  "to_agent": "worker_agent",
  "state": "queued",
  "guard_level": "standard|sensitive|critical",
  "task": {"kind": "audit|fix|deploy|recover", "summary": "...", "refs": ["path:or:issue"]},
  "progress": {"phase": "queued|in_progress|done|failed", "percent": 0},
  "sanitized": true
}
```

Rules:

- `state`/`progress.phase` only ever move forward through `queued -> in_progress -> done|failed`.
- `guard_level: critical` requires explicit user authorization before dispatch.
- Raw secrets, seed words, passphrases, WIFs, tokens, account IDs, emails, and full wallet
  identifiers are never allowed in any payload. Fingerprint or reference a config key instead.
- Failed packets keep their payload and add a `failure` object so the recovery lane can replay
  them without reconstructing intent.

## Shared context and progress

Progress uses two files with separate jobs:

- `context/shared-context.json` — the consolidated brain from the Origin checkout. It is
  imported from the Origin repo and is never rewritten by workflow tooling.
- `workflow/progress.json` — the fleet progress store this repo maintains. Device and agent
  clones stage per-device files at `workflow/snapshots/{device}.json`, then
  `workflow/sync_shared_context.py` folds them in:

```powershell
python workflow/sync_shared_context.py validate          # schema-check manifest + snapshots
python workflow/sync_shared_context.py status            # show provider, repo, device, task states
python workflow/sync_shared_context.py add-snapshot path\to\snapshot.json
python workflow/sync_shared_context.py merge             # fold staged snapshots into workflow/progress.json
```

Merge policy: snapshots may add new task rows and move recorded tasks to a later state. A
snapshot whose task state is behind the recorded state is reported as stale and skipped; the
central file is the arbiter for provider status. Every merge call appends a `history` entry so
each transition stays auditable.

## Workflow phases

1. **Audit** — mock/placeholder, bleed-out, and security findings are collected into
   `local-recovery/docs/AUDITS/` (private). The public summary pointer is
   [`workflow/audit-links.md`](audit-links.md).
2. **Recovery digest** — status, blockers, and next actions are recorded in
   `local-recovery/docs/RECOVERY_DIGEST.md`.
3. **Remediation** — conflict-marker cleanup, secret-history purge, dependency upgrades,
   CI YAML validity. Each item updates the digest and adds a TaskPacket on completion.
4. **Production push** — a release ships only when the `production_gate.blockers_required`
   list in the manifest is clear. The centralized push point is this repo: the
   `workflow-sync-check.yml` workflow gates merges, and deploy targets (Cloud Run, Firebase,
   GitHub Pages) are triggered from here.

## Production gate

Merging to `main` in this hub runs `.github/workflows/workflow-sync-check.yml`, which fails CI
when any tracked file still contains unresolved Git conflict markers or when the manifest or
snapshots fail schema validation. Releases to the business apps are blocked while those checks
fail anywhere in the fleet, matching the blocker list in the manifest.

## Sanitization (inherited, mandatory)

Shared docs, logs, reports, commits, agent messages, and website content follow the guard-level
and sanitization policy in `local-recovery/docs/SESSION_SOURCE_OF_TRUTH.md`. Nothing in this
public hub may contain raw recovery material or live credentials.
