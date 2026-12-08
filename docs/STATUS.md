# Project Status

Read this first when picking up the project. Updated by the lead at the end of every phase.

**Last updated:** 2026-12-08

## Now
- **Current phase:** 0.1 Repo and tooling, **built and awaiting the owner's approval** ([report](phase-reports/0.1-repo-tooling.md), branch `phase/0.1-repo-tooling`)
- **Next phase:** 0.2 `core`: tenant isolation (after approval and merge)
- **Blocked on:** owner's review of 0.1

## Done
| Phase | Result | Report |
| --- | --- | --- |
| Planning | Business report, architecture, delivery plan, decision log, design system, standards | [docs/](README.md) |

## Reminders
- **Before starting phase 0.5:** ask the owner for the product name and brand colour (Q1). The owner asked to be reminded; do not start 0.5 without them.

## Open questions waiting for the owner
See [04-decision-log.md](04-decision-log.md#open-questions-need-the-owners-decision) (Q1–Q7). Q1 (product name and brand colour) is needed by phase 0.5.

## Environment notes
- Owner's machine: Windows 11, Docker Desktop 27 with Compose v2.
- Repo: `github.com/jose-oyuko/ISP-BILLING`, default branch `main`. `gh` CLI not installed; check CI via the GitHub REST API (repo is readable without auth).
- Local ports: web 8010, PostgreSQL 15432 (see D-045).
- MikroTik lab: not set up yet (needed by phase 1.3).
- Daraja sandbox: not set up yet (needed by phase 3.2).
