# Development loop (all repos) — hub copy

Canonical Cursor source: `C:\Users\conor_m5g3qqw\AppData\Local\Cursor\AgentStores\cursor_agent_stores\bc-2c4e0407-e0e6-41bf-a508-cfdb205b9117\files\docs\development-loop.md` (snapshot 2026-11-27). This hub copy is the reconciliation layer; the contract below is kept verbatim. Status section at the top tracks what the 2026-12-08 unified-workflow pass and live repo state already resolved.

## Status reconciliation — 2026-12-08

Verified live against the org:

- **JARVIS**: PRs #2–#6 are no longer open; the lite-mode/CI baseline work is on `main` (`.github/workflows/test.yml` carries the ORC-13/ORC-24 pins and secret-scan job). Only open PR is #21 — Dependabot pip group, **transformers 4.44→5.10.1 and pytest 8→9 are major bumps → Conor go/no-go**.
- **Agent-Brain**: `App Pipeline` startup_failure is fixed on `main` (steps inlined, no private reusable workflow). Open Cursor PRs #7 and #8 per their own bodies; #8 documents merge order #3 → #8 → #6.
- **fence-estimate-tool**: PR #9 and stale draft #7 resolved (0 open PRs).
- **Website-Builder, OmniDev, GenAIMindMapFlowBuilder, fictional-invention**: baseline CI fixes queued as remediation PRs this cycle (see `workflow/progress.json`).

---

# Development loop (all repos)

Org: `Autonomous-Agentic-Workflows`. Snapshot date: 2026-11-27. Raw notes: `internal/repo-survey.md`.

## Scope

Active repos (loop covers these): JARVIS, Agent-Brain, GenAIMindMapFlowBuilder, fence-estimate-tool, fictional-invention, Website-Builder, OmniDev. `memory-palace-with-brain` is a public fork of `SofiaBargues/memory-palace` (not Conor's project) and is excluded, along with the other ~55 forks/mirrors/scratch repos unless Conor promotes one.

## The cycle

One cycle = one repo, one PR. Run cycles per repo in priority order (below). Agent runs 1-7 unattended; Conor appears at the gates marked **[Conor]**.

1. **Triage (per repo, ~read-only).** List open PRs, their checks, failing runs on `main`, new Dependabot PRs, open issues. Update the status log (step 8). Sort the backlog:
   1. broken `main` / red CI on `main`
   2. green PRs awaiting merge
   3. PRs with fixable red CI
   4. features in the repo's "next work" list
   5. dependency bumps
2. **Pick work.** Take the top item. One item per PR. If it needs a product/scope call, a secret, a paid-model choice, or touches licensing/CODEOWNERS/production env, stop and ask **[Conor]**.
3. **Implement.** Branch `cursor/<topic>-<suffix>` off fresh `origin/main`. Smallest diff that does the item. Follow the repo's `AGENTS.md`/`README.md`. No drive-by refactors; no committed logs/secrets/`__pycache__`.
4. **Test locally.** Run the repo's commands (per-repo section). Must pass before pushing: build/compile + tests + lint where they exist. If a repo has no tests, add at least a smoke check for the changed code, or state "untested" in the PR.
5. **PR.** Push, open PR (ready for review) against `main`. Body: what/why, how verified (commands + results), risks, and what Conor must do (secrets, config). Link related PRs.
6. **CI and review follow-up.** Wait for checks; read failures from logs. Fix failures caused by this PR and push. Failures that are pre-existing/baseline (see "Known red CI") are not fixed in the feature PR; list them in the PR and queue a separate baseline-fix item. Address review comments; reply and resolve. Cap: 3 fix rounds per PR, then escalate **[Conor]**.
7. **Merge.** Merge when: all required checks green (or only documented baseline failures), no unresolved review comments, mergeable/clean, no overlap conflict with sibling open PRs (merge in dependency order, rebase the rest). **[Conor]** merges by default; agent may merge only Dependabot patch/minor bumps with green CI, once Conor opts in per repo.
8. **Record status.** After every cycle append to the Cycle log below (or coordinator status): per repo, last run date, open PRs + CI state, `main` health, next item. Delete merged branches. Then go to step 1 for the next repo.

## Stop conditions

Cycle ends (per repo) when: PR merged and status recorded; or awaiting **[Conor]** merge/decision; or 3 failed fix rounds.

Loop pauses entirely when: `main` CI red on a repo (fix that first, nothing else merges there); central CI (`central-actions@v1.0.1`) itself is broken (affects all repos); any secret/credential exposure; a required action is destructive or irreversible (force-push, history rewrite, deleting repos, production deploy).

Loop is "done for now" when every active repo has: green `main`, no open PRs older than 14 days without a recorded reason, and an empty top-3 backlog or an all-blocked-on-Conor backlog.

## Automated vs Conor

| Automated | Needs Conor |
|---|---|
| Survey, triage, status updates | Choosing priorities between repos, scope of features |
| Branch, implement, test, push, open PR | Merging (default), anything touching production/deploy |
| Fix CI failures caused by the PR | Adding repo secrets (e.g. `GITLEAKS_LICENSE`, API keys), enabling GitHub features (dependency graph) |
| Respond to review comments | Licensing, CODEOWNERS, org/central-actions changes, CodeQL default setup |
| Rebase/resolve conflicts among own PRs | Major-version dependency bumps (langchain 1.x, vite 8) go/no-go |
| Close superseded/stale PRs (only after Conor approves) | Deleting repos, archiving, force-push |

## Known red CI (baseline)

- Public/legacy repos: `Code Quality: CodeQL Setup` fails (GitHub default setup).
- JARVIS `main` (fixed in open PR #6, not yet merged): `gitleaks-action@v2` (`GITLEAKS_LICENSE`), `dependency-review-action@v4` (dependency graph disabled), `rhysd/actionlint@v1` missing ref, `git grep` matching `test.yml` itself, `ghp_` example in ToolBench data, missing `hugginggpt/web/package-lock.json`.
- GenAIMindMapFlowBuilder: `backend/requirements_minimal.txt` has `fastapi==0.104.1` + `starlette==1.3.1` (`ResolutionImpossible`).
- Website-Builder: `.github/workflows/ci.yml` uses `cache: 'npm'` with no `package-lock.json` (`bun.lock` repo) and typo `node-node-version: '20'`.
- OmniDev: `.github/workflows/copilot-setup-steps.yml` is an unedited template snippet (`upload-artifact` with empty `path:` and no workflow triggers/jobs); `ci-cd.yml` and `monthly-release.yml` fail.
- OmniDev/Agent-Brain `2026-09-18` `App Pipeline` runs on `main`: `startup_failure` (0 steps; `central-actions` is private). Note `Agent-Brain` PR #1 branch run on `2026-11-26` succeeded.

## Repo sections

Priority order: JARVIS > Agent-Brain > GenAIMindMapFlowBuilder > fence-estimate-tool > fictional-invention > Website-Builder > OmniDev.

### 1. JARVIS (private, `main`)
Fork of `microsoft/JARVIS` (`hugginggpt/`, `easytool/`, `taskbench/`), proprietary license.
- Install/test (after PR #6): `cd hugginggpt/server && pip install -r requirements-lite.txt && python -m pytest -q tests`; `python -m py_compile hugginggpt/server/*.py`. A2A (after PR #5): `python -m pytest hugginggpt_a2a`. Web: `cd hugginggpt/web && npm ci && npm run build`. Run: `python awesome_chat.py --config configs/config.lite.yaml --mode cli`. Env: `OPENAI_API_KEY`, `HUGGINGFACE_ACCESS_TOKEN`.
- State: see Status reconciliation at the top of this file (2026-12-08).

### 2. Agent-Brain (public, `main`)
208 Fence & Gate Autonomous Business Engine (FastAPI `main.py`) + Stripe Webhook Receiver + Audit/Merkle Service + unified workflow hub (`workflow/`, `context/`).
- Install/test: `pip install -r requirements.txt pytest && pytest tests/ -q`. Run: `uvicorn main:app --host 0.0.0.0 --port 8080`. Docker: `docker build .`.
- State: see Status reconciliation — open Cursor PRs #7/#8 define the current merge train.

### 3. GenAIMindMapFlowBuilder (public, `main`)
FastAPI backend (`backend/app.py`, 5 routers) + React/Vite (`frontend/`); Neurite integration; Claude/Ollama dispatch workflows.
- Test: `pip install -r backend/requirements_minimal.txt && python -c "from backend.routers import flows, qa, ingestion, sql, nodes"`; `cd frontend && npm ci && npm run build`. Keep `backend/app.py` router registrations in sync with `pr-checks.yml`.
- State: dependency pin fix is queued this cycle; `vite` 8 PR #1 is a major bump → Conor go/no-go.

### 4. fence-estimate-tool (public, `main`)
FastAPI estimator on Gemini 2.5 Flash / Vertex AI (`litellm`) for 208 Fence & Gate; Dockerfile.
- Commands: `pip install -r requirements.txt && uvicorn main:app --host 0.0.0.0 --port 8080`; `docker build .`. Needs Vertex credentials.
- State: no open PRs; pytest smoke tests for `/estimate` and `/info` remain queued feature work.

### 5. fictional-invention (public, `main`) - vertex_orchestrator
CrewAI/AutoGen/Aider routed through Vertex AI; REST server; recovery module.
- Commands: `pip install -e .[dev] && pytest tests/ -q` (44 tests); `PYTHONPATH=src python -m vertex_orchestrator.server`. Env: `GOOGLE_CLOUD_PROJECT` (required), `ORCHESTRATOR_API_KEY`.
- State: 0 open PRs; App Pipeline green (`2026-10-08`). pytest CI workflow + stray-file cleanup queued this cycle.

### 6. Website-Builder (public, `main`)
Vite + React 19 + Firebase + Gemini (`bun.lock`, Vitest).
- Commands: `npm install && npm run build && npm test`.
- State: `ci.yml` fix (Bun-aware runner, remove npm cache) queued this cycle; `firebase-applet-config.json` public-config check pending.

### 7. OmniDev (public, `main`) - DevGate Android
Kotlin/Compose Android app, 5 AI providers.
- Commands: `./gradlew assembleDebug` / `./gradlew lint` (JDK 17+); copy `.env.example` to `.env`.
- State: broken `copilot-setup-steps.yml` replacement queued this cycle; `ci-cd.yml` needs a local lint/test diagnosis on a networked device.
