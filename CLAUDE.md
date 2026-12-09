# ISP Billing: rules for agents

Multi-tenant ISP billing SaaS for Kenyan ISPs and hotspot operators (MikroTik, M-Pesa, FreeRADIUS). Positioning: **"Never lose a shilling, never fail an audit."** Built by a solo owner working with Claude.

## Start here, every session

1. Read [docs/STATUS.md](docs/STATUS.md): current phase and what's next.
2. Read the current phase in [docs/03-delivery-plan.md](docs/03-delivery-plan.md).
3. Skim [docs/04-decision-log.md](docs/04-decision-log.md). Decisions there are binding.
4. Detailed rules: [docs/06-engineering-standards.md](docs/06-engineering-standards.md). Design: [docs/05-design-system.md](docs/05-design-system.md). Architecture: [docs/02-technical-requirements-architecture.md](docs/02-technical-requirements-architecture.md).

## Workflow (non-negotiable)

- Work on **one phase at a time**, on branch `phase/<id>-<short-name>`.
- Post a short brief before building (goal, scope, files, out of scope, test plan).
- Never build anything from a later phase, even if it seems handy.
- Finish with: tests passing (locally, including `uvx pre-commit run --all-files` and the Docker build) → code/security review → report in `docs/phase-reports/<id>-<name>.md` from `TEMPLATE.md` → update `docs/STATUS.md`.
- Then **STOP and wait for the owner's approval**. Never start the next phase on your own.
- **Never commit, push, merge or tag unless the owner explicitly says so** ("commit", "merge", "approved, merge"). Work stays as uncommitted changes in the working tree until then. Creating a branch is fine. After the owner says commit: commit → push → wait for GitHub CI to pass → merge only if the owner said merge. If CI fails, fix and report before merging.
- If a decision in the log looks wrong, stop and propose a change. Don't work around it.
- If something is unclear, ask the owner rather than guess on anything that affects money, security, network config or scope.

## Stack (see decision log)

Django 5 + DRF (Python 3.12, uv, ruff, pytest) · PostgreSQL 16 with RLS · Redis + Celery/Beat · FreeRADIUS 3 (SQL module) · WireGuard · RouterOS 7 API-SSL (librouteros) · React + Vite + TypeScript + Tailwind + shadcn/ui + TanStack Query · server-rendered captive portal · Docker Compose · GitHub Actions.

## Architecture rules

- Apps live in `backend/apps/<app>/`. Layers (D-012), never import upward:
  `core tenants accounts audit notifications` → `network radius` → `customers catalog hotspot` → `payments billing` → `reports compliance support`.
- Other apps are used only through their `services.py` / `selectors.py`. Never write another app's models.
- Upward news goes by events in `events.py`, sent with `apps.core.events.on_commit` (keeps the tenant context; never plain `transaction.on_commit` for tenant work). Receivers are idempotent. Exception: changes the audit log records send their events synchronously inside the transaction (D-063).
- Slow, external, scheduled or retried work goes in Celery tasks (idempotent, pass IDs).
- Views thin → services hold logic → models hold data.
- Every tenant-owned model inherits `apps.core.models.TenantModel` and its creating migration calls `enable_tenant_rls("<table>")` (a test enforces this). Celery tasks take `tenant_id` and run inside `tenant_context()`. `unscoped()` only for justified platform-level work. The app's DB role must never be a superuser (check `core.E001`).
- Shared helpers live in `apps/core`: `money` (cents), `phones` (normalise/format/mask), `crypto` + `fields.EncryptedTextField` (secrets), `exceptions.DomainError` (business errors → API 4xx), `api.pagination`.
- Only the `radius` app writes FreeRADIUS tables. Logins come from RADIUS (pull), never from pushing router commands.

## Auth rules

- Every tenant API view sets `permission_classes = [Can("<capability>")]` (`apps/accounts/permissions.py`). Add new capabilities to `apps/accounts/roles.py`; never check role names in views.
- The request's ISP comes only from `request.membership` (set by `TenantMiddleware`), never from a client-supplied tenant ID.
- Unauthenticated POST endpoints need `csrf_protect` and a `throttle_scope`.
- Responses must not reveal whether an email has an account.

## Money rules

- Amounts are integer cents (`amount_cents`). Never floats.
- Save the raw `PaymentEvent` first, then process. Payments unique on (channel, provider receipt).
- Never drop a payment: unmatched or wrong amounts go to the unmatched inbox / wallet.
- Verify every callback (token + IP for Daraja, HMAC for Kopokopo) and confirm with the provider before granting value.
- We never hold customer money; each tenant uses its own paybill/till (D-004).
- Money records and audit logs are never edited or deleted; corrections are new entries.

## Security rules

- No secrets in code or git, ever. Use environment variables; tenant provider credentials are encrypted in the DB.
- Every API view has explicit permission classes. Default deny. Test each role and cross-tenant access.
- Session cookie auth + CSRF; no tokens in localStorage. Argon2. 2FA for Owner/Admin.
- Rate-limit login, OTP, reset, checkout and voucher endpoints.
- Never log secrets, passwords, OTPs or credentials; mask phone numbers in logs.
- Run the security review on any phase touching money, auth, callbacks or routers.

## Network rules

- RouterOS 7.x only. Routers reached only over WireGuard (`10.64.0.0/16`, one /32 each).
- Unique random RADIUS secret per router. RADIUS/CoA (UDP 1812/1813/3799) only over the tunnel.
- Generated router scripts live in `infra/mikrotik/`, are idempotent, harden management (no telnet/ftp/www/plain api; api-ssl on tunnel only), set NTP, use a least-privilege API user.
- Test router-facing changes on MikroTik CHR before any real router.
- Router naming: `<tenant>-<site>-<role><n>`.

## Code style

- Simple and readable over clever. Only what the phase needs. Justify every new dependency in the report.
- Python: type hints on services/tasks, ruff (line length 100), docstrings say *why*.
- TypeScript strict; API types generated from OpenAPI; design tokens only, no hard-coded colours.
- Times stored UTC, shown EAT. Phones stored `2547XXXXXXXX`, shown `0712 345 678`.
- Archive business records instead of deleting them.
- Every bug fix gets a failing-first test. Coverage: payments 95%, radius/billing 90%, others 80%.

## Multi-agent rules (details: standards doc section 8)

- The lead session owns the phase, merges, and talks to the owner.
- Every writing agent works in its **own git worktree and branch**, and may change only the folders named in its task.
- Only the lead edits shared files: `backend/config/**`, root URLs, `compose*.yaml`, dependency files and locks, `CLAUDE.md`, `AGENTS.md`, `docs/04-decision-log.md`, `docs/STATUS.md`.
- One agent per app creates migrations in a phase.
- Parallel backend/frontend work starts only after the lead commits the API contract (OpenAPI).
- Agents hand back: changes, files, test output, open issues. They never merge to `main` and never start a phase.
- **Exception to the no-commit rule (owner-approved 2026-12-08):** agents may make local commits inside their own scratch worktree branches (`agent/<phase>-<task>`), which are never pushed. The lead brings that work into the phase branch with `git merge --squash --no-commit`, so it arrives uncommitted and the owner still decides when to commit. Delete scratch branches/worktrees after integration.

## Commands

Everything runs in Docker (see [README.md](README.md)). From the repo root:

| Task | Command |
| --- | --- |
| Start stack | `docker compose up -d --build` (PowerShell helper: `.\scripts\dev.ps1 up`) |
| Tests | `docker compose run --rm web pytest` (add `--cov` for coverage) |
| Lint / format | `docker compose run --rm web ruff check .` · `ruff format .` |
| Migrations | `docker compose run --rm web python manage.py makemigrations` / `migrate` |
| Missing-migration check | `docker compose run --rm web python manage.py makemigrations --check --dry-run --settings=config.settings.test` |
| All pre-commit hooks | `uvx pre-commit run --all-files` |
| Dashboard checks | in `frontend/dashboard`: `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` |
| API contract | `docker compose run --rm web python manage.py spectacular --file openapi.yaml`, then `npm run api:types` in `frontend/dashboard` (both are checked in CI) |
| End-to-end | stack up (worker included) + `DEMO_PASSWORD=... DEMO_TOTP_SECRET=... python manage.py create_demo_users`, then `npx playwright test smoke` in `frontend/dashboard` with the same two variables |

Local URLs: dashboard http://localhost:5173 (Vite, proxies `/api` to Django), API http://localhost:8010 (health at `/health`), PostgreSQL on `localhost:15432`. Non-default host ports because the owner's machine already runs PostgreSQL on 5432/5433, Redis on 6379 and another app on 8000. Redis has no host port.

Settings: `config.settings.dev|test|prod`, all values from environment (`.env`, copied from `.env.example`). Tests always use `config.settings.test` (forced by `--ds` in `pyproject.toml`).

## Environment

Owner's machine: Windows 11 with Docker Desktop (Compose v2). Shells: PowerShell and Git Bash. Repo: `github.com/jose-oyuko/ISP-BILLING`, branch `main`.
