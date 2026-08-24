---
title: MasterRecovery3
created: 2026-08-21T22:10:12Z
updated: 2026-08-21T22:10:12Z
type: entity
tags: ["recovery", "agents", "models"]
sources:
  - shared-context.json:projects.master-recovery-3
  - contextmap.py
confidence: medium
contested: false
contradictions: []
---
# MasterRecovery3

**Slug:** `master-recovery-3`
**Status:** active
**Root:** `C:\Users\jayla\MasterRecoveryAgents`
**Owners:** conor-ops

## Summary

BTC/LTC seed+passphrase recovery orchestration. Config-driven secrets, redacting logger, AddressDeriver BIP44/49/84, unified LLM router.

## Completed

- config/recovery.json git-ignored secrets pattern
- Redacting logger
- AddressDeriver (BIP44/49/84 x160)
- Unified LLM router (Ollama->Vertex->OpenRouter->Together)
- CI: copilot-setup-steps + gemini-dispatch
- First recovery hit Feb 26 (1 BTC)
- Cross-platform path fixes: sync_env.py + integration_cli.py committed (0c7a249, 5598566), Dropbox default-deny under WSL, 18/18 tests pass

## Next

- Report results into shared map

## Links

Related entities: [[master-recovery-2]] [[agent-hub-mr4]]
