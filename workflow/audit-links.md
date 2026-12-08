# Audit index (public-safe)

Detailed audit deliverables are maintained in the private recovery workspace so sanitized
content and raw evidence never leak into a public repository.

| Deliverable | File | Scope |
|---|---|---|
| Mock and placeholder data audit | `local-recovery/docs/AUDITS/mock_data_audit.md` | JARVIS, Website-Builder, Numera2, Klarity Finance, fence-estimate-tool |
| Bleed-out log | `local-recovery/docs/AUDITS/bleed_out_log.md` | sensitive material committed in repo history |
| Security findings | `local-recovery/docs/AUDITS/security_findings.md` | vulnerability report with severity and remediation |
| Recovery digest | `local-recovery/docs/RECOVERY_DIGEST.md` | recovery status, blockers, next actions |
| Production push plan | `local-recovery/docs/PRODUCTION_PUSH_PLAN.md` | billing locks and centralized production gate |

Repo: <https://github.com/Autonomous-Agentic-Workflows/local-recovery>

Every audit entry also records a matching TaskPacket id in `workflow/progress.json`.
