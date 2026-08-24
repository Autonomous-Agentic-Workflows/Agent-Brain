# Cross-Project Roadmap — 2026-08-20

> Canonical store: `C:\Users\jayla\Agent-Brain\context\shared-context.json`
> This file is the human view. Regenerate/refresh from the JSON map; do not hand-maintain divergent copies.

## Portfolio at a Glance

| Project | Status | Root / GCP | One-liner |
|---|---|---|---|
| The Fence Tool (208 F&G Estimator) | active, first revenue | `Agent-Brain/`, GCP `gen-lang-client-0999709111` | FastAPI quote engine + Stripe invoicing; live acct `acct_1SaLhrK0SmOAVeBS` |
| MasterRecovery2 | archived | `MasterRecoveryAgents/archive/` | superseded by MR3 |
| MasterRecovery3 | active | `C:\Users\jayla\MasterRecoveryAgents` | BTC/LTC seed+passphrase recovery orchestration, 4-agent config |
| MasterRecovery4 / agent-hub | active | `agent-hub/`, GCP `master-recovery-hub-2026` | CrewAI+AutoGen+Aider on Vertex, orchestrator :8000, 31/31 tests |
| Agent-Brain | active (now canonical for shared context) | `C:\Users\jayla\Agent-Brain` | actually the 208 F&G business engine API |
| Finance cluster (Solventless/Numera2/FlowState/Klarity) | decision needed | — | merge pending; Klarity fixed |
| ReflexBus | live | :18889 | billing/workers/loops/firecrawl/cloud_escalation |

## The Fence Tool — progress & next

Completed
- FastAPI quote engine (material/gate rates, lead logging to `C:\Users\jayla\data\leads.jsonl`)
- Stripe account live (acct_1SaLhrK0SmOAVeBS); first revenue: $217 GMV, $21.70 take (10%)
- Estimator UI shipped as static HTML (Downloads/fence-gate-estimator.html)
- ReflexBus NEW_FENCE_LEAD notification hook on :18889

In progress / next
- Move estimator HTML into Agent-Brain as a served route (out of Downloads)
- Wire Stripe webhooks to :18892
- Push leads into BigQuery for enterprise inheritance
- Quote PDF/email send path

## MasterRecovery lineage — progress & next

Completed (MR2 → MR3)
- MR2 scripts archived (`archive/old_clawdbot/`, `old_jarvis/`, `old_scripts/`)
- MR3: config-driven secrets (git-ignored `config/recovery.json`), redacting logger, `AddressDeriver` (BIP44/49/84 ×160), unified LLM router (Ollama → Vertex → OpenRouter → Together)
- CI: copilot-setup-steps (dep order), gemini-dispatch (@gemini-cli review/triage/approve)
- First recovery hit: Feb 26 (1 BTC)

Next (MR3 → MR4)
- MR4 = GCP `master-recovery-hub-2026` + agent-hub orchestration layer
- Deploy Sentinel DR (configs ready in `agent-hub/configs/sentinel-dr`, not deployed)
- Consolidate recovery results reporting into this shared map

## agent-hub / vertex_orchestrator — progress & next

Completed
- CrewAI 0.95, AutoGen 0.7.5, Aider 0.86.2 on Vertex `gemini-2.5-pro` — all live
- Orchestrator API :8000 with /execute, /batch, /recovery/* endpoints; `ORCHESTRATOR_API_KEY` auth
- 31/31 tests; WIF (no static keys), zero data retention, GDPR aware, us-central1

Next
- Sentinel DR deploy
- Shared context map (THIS) consumed on agent start
- SSE mesh across ReflexBus (pending)

## Cross-cutting pending
- Wire SSE mesh across agents/ReflexBus
- Stripe webhook receiver on :18892
- DCC security review
- DevGate completion
- Finance cluster merge decision + execution
- Sentinel DR deployment

---
Generated 2026-08-20 by Hermes (kimi-k3:cloud). Source of truth: `contextmap.py get projects`.
