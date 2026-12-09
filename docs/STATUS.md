# Project Status

Read this first when picking up the project. Updated by the lead at the end of every phase.

**Last updated:** 2026-12-09

## Now
- **Current phase:** 0.6 staff management and two-factor login, **built, uncommitted, awaiting the owner's approval** ([report](phase-reports/0.6-team-2fa.md), branch `phase/0.6-team-2fa`)
- **Next phase:** 1.1 `network` (sites, routers, IP pools) and 2.1 `customers` can start after 0.6 (two tracks, D-061)
- **Blocked on:** owner's review of 0.6

## Done
| Phase | Result | Report |
| --- | --- | --- |
| Planning | Business report, architecture, delivery plan, decision log, design system, standards | [docs/](README.md) |
| 0.1 Repo and tooling | Merged 2026-12-08, tag `v0.1.1` | [report](phase-reports/0.1-repo-tooling.md) |
| 0.2 `core` tenant isolation | Merged 2026-12-08, tag `v0.1.2`, CI green | [report](phase-reports/0.2-core-tenancy.md) |
| 0.3 `tenants` + `accounts` | Merged 2026-12-08, tag `v0.1.3`, CI green | [report](phase-reports/0.3-tenants-accounts.md) |
| 0.4 `audit` | Merged 2026-12-08, tag `v0.1.4`, CI green | [report](phase-reports/0.4-audit.md) |
| 0.5 Design system and dashboard shell | Merged 2026-12-09, tag `v0.1.5`, CI green | [report](phase-reports/0.5-dashboard-shell.md) |

## Reminders
- **No commits, pushes, merges or tags until the owner says so** (rule added 2026-12-08).
- Two-factor login is required for owners, admins and platform staff (D-067). Local demo accounts: see the 0.6 report, "How to try it yourself".
- Q1 answered 2026-12-08: the product name is a platform setting the owner sets later (D-064); palette Stripe-inspired (D-065).

## Open questions waiting for the owner
See [04-decision-log.md](04-decision-log.md#open-questions-need-the-owners-decision) (Q2–Q7).

## Environment notes
- Owner's machine: Windows 11, Docker Desktop 27 with Compose v2.
- Repo: `github.com/jose-oyuko/ISP-BILLING`, default branch `main`. `gh` CLI not installed; check CI via the GitHub REST API (repo is readable without auth).
- Local ports: dashboard 5173, web 8010, PostgreSQL 15432 (see D-045, D-066).
- MikroTik lab: not set up yet (needed by phase 1.3).
- Daraja sandbox: not set up yet (needed by phase 3.2).
