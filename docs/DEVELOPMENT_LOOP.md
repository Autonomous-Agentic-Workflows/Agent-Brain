# Development loop (all repos) — hub copy

Canonical Cursor source: `C:\Users\conor_m5g3qqw\AppData\Local\Cursor\AgentStores\cursor_agent_stores\bc-2c4e0407-e0e6-41bf-a508-cfdb205b9117\files\docs\development-loop.md` (snapshot 2026-11-27). This hub copy is the reconciliation layer; the contract below is kept verbatim. The Status section and Cycle log track what the live repo state has already resolved.

## Status reconciliation — 2026-12-09 (second pass)

Live-verified: full per-repo table in [`REPO_CONTEXT_MAP.md`](REPO_CONTEXT_MAP.md).

- **All "Known red CI (baseline)" items below are RESOLVED except two org-config reds** — CodeQL default-setup (public repos) and GitHub Pages enablement (`fence-estimate-tool` deploy FAILED, `Website-Builder` deploy cancelled).
- JARVIS main GREEN; only open PR is Dependabot #21 (**transformers 5 majors → Conor go/no-go**).
- Agent-Brain main GREEN; Cursor PRs #7/#8 define the open merge train.
- GenAIMindMapFlowBuilder, Website-Builder, OmniDev: baseline fixes landed today; mains GREEN.
- fence-estimate-tool: app CI GREEN via local reusable pipeline; Pages deploy red (org gate).
- fictional-invention: App Pipeline still red on main → **PR #3** (inline steps, drop private caller) opened and awaiting Conor merge.

## Cycle log — 2026-12-08/09 (hub-copy pass)

- Surveyed all 7 loop repos plus Numera2/Klarity via git API tooling: PR lists, latest `main` push runs, combined statuses.
- Confirmed the Cursor pod's 2026-12-08 session landed: OmniDev CI repairs (#1..#7), GenA fastapi/starlette fix (#4), fence pydantic/litellm + local reusable pipeline (#11), WB ci.yml fix, fictional-invention pytest workflow + cleanup (#1), JARVIS baseline (former #6), fence PR #9/#7 resolution, Agent-Brain merge-train PRs #7/#8.
- Opened fictional-invention **PR #3** to clear the last failing main.
- Superseded/verified stale claims in this document; per-repo "State" lines now point at live-verified rows.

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

> Verified 2026-12-09: every item below whose fix did not require org config has landed on `main` (see Status reconciliation). Remaining org-config reds: CodeQL default-setup failures on public repos; GitHub Pages deploys (`fence-estimate-tool` FAIL, `Website-Builder` CANCELLED).

## Repo sections

Priority order: JARVIS > Agent-Brain > GenAIMindMapFlowBuilder > fence-estimate-tool > fictional-invention > Website-Builder > OmniDev.

Per-repo commands and detail from the 2026-11-27 snapshot remain valid and are now summarized in [`REPO_CONTEXT_MAP.md`](REPO_CONTEXT_MAP.md); state lines there are live-verified and replace the stale per-repo states of this snapshot.
