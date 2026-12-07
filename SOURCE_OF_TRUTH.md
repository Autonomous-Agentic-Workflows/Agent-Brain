# Source of truth (moved)

**Canonical agent memory is no longer this repository.**

As of 6 Dec 2026 (America/Denver), the unified source of truth is:

**Origin `conor-gomes/agent-brain`** — local SQLite context map, graph, and palaces.

This GitHub repo keeps the 208 F&G business/API code and a **legacy snapshot** of `context/shared-context.json` plus `context/wiki/`. Those files are historical. New facts and decisions go into Origin agent-brain.

To ingest this checkout's legacy `context/` into Origin, run from the **Origin** `conor-gomes/agent-brain` working tree and pass an absolute path to this repo's `context` directory (this GitHub repo has no `package.json` / `brain` script):

```bash
# cwd: Origin conor-gomes/agent-brain
npm run brain -- consolidate /absolute/path/to/Autonomous-Agentic-Workflows/Agent-Brain/context --source agent:consolidate
```

Recovery procedures and secrets must never be copied into either store. See Linear ORC-20 / ORC-22.
