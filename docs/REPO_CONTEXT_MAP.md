# Repo context map — Autonomous-Agentic-Workflows

Mapped 2026-12-08/09 with the GitHub git/API tooling (branches, workflow runs, PRs, combined statuses).
Machine registry: `workflow/manifest.json` · Fleet states: `workflow/progress.json` · Cycle contract: `docs/DEVELOPMENT_LOOP.md`.

## Active loop repos (priority order)

| # | Repo | Visibility | main CI (latest push) | Open PRs | State / next item |
|---|---|---|---|---|---|
| 1 | **JARVIS** | private | GREEN — App Pipeline 48, test 72, security 72 all success (head `cb0072a`) | #21 Dependabot pip group (diffusers→0.38, **transformers→5.10.1 major**, pytest→9 major) | Lite-mode/CI baseline landed on main via former #6. PR #21 majors → Conor go/no-go. |
| 2 | **Agent-Brain** | public | GREEN — App Pipeline 41, workflow-sync-check 16, Tests 28 all success (head `d6486d7`) | #7 docs refresh (dep #5), #8 ORC-93 stripe fail-closed | Cursor merge train #3 → #8 → #6 still in flight per #8's body; unify with my hub commits when merging. |
| 3 | **GenAIMindMapFlowBuilder** | public | GREEN — Backend CI 11 + Neurite Integration 25 success (head `da90217`, PR #4 merged) | — | fastapi/starlette conflict resolved; private central-actions caller dropped; python-multipart pinned 0.0.20. |
| 4 | **fence-estimate-tool** | public | AMBER — App Pipeline 12 (local reusable) + Requirements 6 success; **Deploy static content to Pages run 9 FAILED** (head `4d9fc95`) | — | pydantic==2.14.4 + litellm==1.93.2 landed via #11. Only red = Pages deploy → org Pages enablement / branch setting is a Conor gate. pytest smoke tests for `/estimate`,`/info` still queued feature work. |
| 5 | **fictional-invention** | public | RED — App Pipeline run 5 startup_failure on main (head `498226a`) | **#3** (this session) — inline pipeline steps, drop private central-actions caller | Pytest workflow + stray-file cleanup landed via #1. Merge #3 → main green. |
| 6 | **Website-Builder** | public | GREEN — CI/CD Pipeline run 23 success (head `1093b19`) | — | ci.yml fixed (node 20, no npm cache). New `deploy-pages.yml` run 1 CANCELLED → Pages enablement gate. |
| 7 | **OmniDev** | public | GREEN — DevGate CI/CD run 21 success (head `409b722`) | — | copilot-setup, ci-cd, monthly-release all repaired (PRs #1, #4, #7 landed); private App Pipeline caller removed (#7). |

## Supporting repos outside the loop contract

| Repo | Visibility | Role | State |
|---|---|---|---|
| **Numera2** | public | Fintech app (Stripe payment link) | **BLOCKED**: committed merge-conflict markers across src/build/metadata + Homebook variant; needs payment-stack decision. Tracked in `local-recovery/docs/AUDITS/bleed_out_log.md` §S2. |
| **Klarity_Finance** | private (clone) | Fintech app | No tracked mock/conflict hits in audit pass; no loop lane yet. |
| **Website-Builder** (loop) / **lab site** | public | The lab's hosted hub site | Live at autonomous-agentic-lab.leaflesspine5.chatgpt.site (Sites public deploy); source in `Agent-Brain/site/`. |
| **MasterRecovery3 / local-recovery / MasterRecoveryAgents** | private | Recovery platform, sanitized workspace, API catalog | Recovery track on hold pending purge-runbook authorization (`local-recovery/docs/ops/PURGE_RUNBOOK.md`); Agent-Brain-style API catalog live. |
| **agents-cli / council-of-high-intelligence** | public | Provider tooling forks | Consumed by the workstation provider matrix (claude/codex/gemini/grok/dsh/ollama). |
| **central-actions** | private | Legacy shared CI | Root cause of public-repo pipeline startup failures; superseded repo-by-repo (Agent-Brain, GenAI #4, OmniDev #7, fence local reusable, fictional-invention #3 pending). Decision to go public belongs to Conor. |
| **JARVIS-broken-backup, explore/aider/mindsdb/rclone/testdisk/btcrecover/termux forks, demo repos** | mixed | Mirrors, scratch, forks | Excluded from the loop contract per its scope note. |

## Cross-repo context wiring (this map's sources)

- **Hub**: `Agent-Brain` — manifest (providers/repos/devices/clis), loop contract, sync CLI, gate CI, audits index, lab site.
- **Fleet ops**: `local-recovery` — orchestrators/managers/worker scripts, `agent_messages/` bus, `docs/AUDITS/*`, `RECOVERY_DIGEST.md`, `PRODUCTION_PUSH_PLAN.md`, purge runbook.
- **Verification trail per row**: GitHub Actions run IDs cited in the table; per-device snapshots in `Agent-Brain/workflow/snapshots/`.
- **Live site**: https://autonomous-agentic-lab.leaflesspine5.chatgpt.site

## Conor gates currently blocking "done-for-now"

1. Merge `fictional-invention` **PR #3** (last red main in the loop).
2. JARVIS **#21** majors go/no-go.
3. Pages enablement for `fence-estimate-tool` + `Website-Builder` deploys.
4. Numera2 payment-stack decision.
5. Purge-runbook authorization (recovery track); Drive-mirror auth when the connector recovers.
