---
title: agent-hub / vertex_orchestrator (MasterRecovery4)
created: 2026-08-21T22:10:12Z
updated: 2026-08-21T22:10:12Z
type: entity
tags: ["agents", "infra", "models", "recovery"]
sources:
  - shared-context.json:projects.agent-hub-mr4
  - contextmap.py
confidence: medium
contested: false
contradictions: []
---
# agent-hub / vertex_orchestrator (MasterRecovery4)

**Slug:** `agent-hub-mr4`
**Status:** active
**Root:** `C:\Users\jayla\agent-hub`
**Owners:** conor-ops

## Summary

CrewAI+AutoGen+Aider on Vertex gemini-2.5-pro. Orchestrator API :8000. Workload Identity Federation (no static keys), zero retention, GDPR aware. 31/31 tests.

## Completed

- CrewAI 0.95 / AutoGen 0.7.5 / Aider 0.86.2 live
- Orchestrator :8000 with /execute /batch /recovery/*
- 31/31 tests
- 4 GCP projects wired (MR4 primary)
- Sentinel DR deployed in beta/dry-run mode — 6 heartbeats verified in BigQuery dr_state.audit_logs
- Sentinel DR deployed in BETA/dry-run: configs/sentinel-dr/sentinel_dr.py, 60s heartbeat, 6 records in BigQuery master-recovery-hub-2026.dr_state.audit_logs + local JSONL, 0 destructive actions (3 gated by DRY_RUN=true)
- OpenCode fixed + upgraded 0.0.55 (archived Go) -> 1.18.21; dual-provider config live: ollama local default + google-vertex (gemini-2.5-pro/flash via ADC, master-recovery-hub-2026, us-central1)
- lib/phase2_fleet_runner.py + lib/unified_gateway.py cross-platform fixes with JAYLA_HOME env override (10/10 tests pass, no git repo on lib/)

## Next

- Switch Sentinel DR from beta to production (requires user confirmation)
- Consume shared context map on agent start
- SSE mesh across ReflexBus

## Links

Related entities: [[master-recovery-3]] [[agent-brain]]

## External links

- **gcp**: `master-recovery-hub-2026`
- **service**: `localhost:8000`
- **sentinel_dr**: `agent-hub/configs/sentinel-dr/sentinel_dr.py (beta dry-run)`
