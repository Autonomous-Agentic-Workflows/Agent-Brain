# Agent-Brain (legacy shared map + fence business API)

Created for Conor Gomes / Autonomous-Agentic-Workflows.

## Memory source of truth

**Moved.** The unified agent memory is Origin `conor-gomes/agent-brain`. See [SOURCE_OF_TRUTH.md](SOURCE_OF_TRUTH.md).

The `context/` tree here (`shared-context.json`, `contextmap.py`, `wiki/`) is a **legacy snapshot** from Aug 2026. Ingest it into Origin with `consolidate`; do not treat this JSON file as live SoT going forward.

## What still lives here

- Fence / 208 F&G business engine pieces (`main.py`, Stripe webhook helpers, audit services)
- Docs under `docs/` for webhook setup (no secret values)

## Safety

Do not commit recovery mnemonics, WIF keys, or live API secrets. Wallet recovery material belongs outside git (Linear ORC-20 / ORC-22).
