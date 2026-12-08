# Engineering Standards

The detailed rules for writing code, configuring networks, testing and working with multiple agents. [CLAUDE.md](../CLAUDE.md) summarises the must-follow points; this file explains them.

## 1. Guiding idea: simple, working, secure

- Prefer the plain, obvious solution. A new developer should understand any function in about a minute.
- No clever metaprogramming, no deep class hierarchies, no generic "frameworks" inside the project.
- Build only what the current phase needs. No speculative options or settings.
- Boring, well-known libraries over new or niche ones. Every new dependency must be justified in the phase report.
- When in doubt, write it so it's easy to delete or change later.

## 2. Backend (Python / Django)

### Structure of every app

```text
backend/apps/<app>/
  __init__.py
  apps.py
  models.py          # data only: fields, constraints, simple properties
  services.py        # business logic; the app's public interface for other apps
  selectors.py       # optional: read-only query helpers when queries get long
  events.py          # signals this app sends (if any)
  receivers.py       # handlers for other apps' signals (if any), connected in apps.py
  tasks.py           # Celery tasks: thin wrappers that call services
  admin.py
  api/
    serializers.py
    views.py
    urls.py
    permissions.py   # if app-specific
  migrations/
  tests/
    factories.py
    test_services.py
    test_api.py
    ...
```

### Rules

- **Views are thin:** validate input (serializer), check permission, call one service, return output.
- **Services hold logic:** plain functions with type hints, keyword arguments for anything non-obvious, docstring explaining *why*. They run inside `transaction.atomic()` when they write.
- **Models hold data:** fields, `Meta` constraints (unique, check), `__str__`. No calls to external services from models or `save()`.
- **Cross-app access:** call the other app's `services.py` or `selectors.py`. Reading another app's model in a query is allowed; writing to it is not.
- **Layer direction:** follow D-012. No imports from a higher layer.
- **Events:** sent with `apps.core.events.on_commit` (keeps the tenant context). Receivers must be idempotent and should usually just enqueue a Celery task.
- **Tasks:** idempotent, safe to retry, with explicit retry/backoff settings. Pass IDs, not model objects.
- **Tenant-owned data (D-015, D-046):**
  - New tenant model: inherit `apps.core.models.TenantModel`, and add `enable_tenant_rls("<app>_<model>")` (from `apps.core.rls`) to the migration that creates the table. A test fails if you forget.
  - Requests get their tenant from middleware (from phase 0.3). Celery tasks receive `tenant_id` as an argument and wrap their work in `with tenant_context(tenant_id):`.
  - `unscoped()` only for platform-level work across tenants (e.g. a nightly job that loops over tenants and then enters `tenant_context` for each). Never to silence `NoTenantSelected` in tenant code. Each use must be justified in the phase report.
  - Data migrations on tenant tables must run inside `unscoped()`, or they will see no rows.
  - After-commit work (events, tasks): use `apps.core.events.on_commit`, not `transaction.on_commit`, so it runs in the tenant context it was registered in.
  - No `ManyToManyField` on a tenant model without a `through=` model that is itself a `TenantModel` (auto-created link tables have no tenant column; a test blocks it).
  - Iterating big tables: batch by primary key; server-side cursors are disabled (D-046).
  - Never connect the app as a PostgreSQL superuser; the system check `core.E001` blocks it.
- **Database:** enforce rules with constraints (unique, check, foreign keys), not only in Python. Use `select_for_update()` when two workers might change the same row (payments, wallets, vouchers).
- **Money:** integer cents (`amount_cents`), never `float`. Use the `core` money helpers for display.
- **Time:** timezone-aware datetimes, stored in UTC; use `django.utils.timezone.now()`. Schedules in EAT.
- **Settings:** from environment variables only, documented in `.env.example`. Production refuses to start if a required secret is missing.
- **Naming:** clear full words (`subscription`, not `sub`) in public functions; verbs for services (`apply_payment`, `suspend_subscription`).
- **Errors:** raise specific exceptions in services (`PaymentAlreadyApplied`); the API layer converts them to the standard error shape (D-023).
- **Logging:** structured logs with `tenant_id`, request ID and object IDs. Never log secrets, passwords, OTP codes, full card or credential data. Mask phone numbers in logs (`2547****678`).
- **Style:** ruff for lint and format; line length 100; type hints on all service and task functions.

### API endpoints checklist
- Permission: `Can("<capability>")`; test every role, unauthenticated, and another ISP's user.
- Tenant comes from `request.membership`; never accept a tenant ID from the client for scoping.
- Unauthenticated POSTs: `@method_decorator(csrf_protect, name="dispatch")` + `throttle_scope`.
- Errors via `DomainError` subclasses or serializer validation, so they use the standard format.
- Changes go through a service that sends an event in its own `events.py`, synchronously inside the transaction; `audit/receivers.py` records it (D-063). Add a test that the entry appears. Never put secrets in event payloads.
- Tests that need real commits (`django_db(transaction=True)`) must not write audit entries: the test runner can only empty an empty audit log.

## 3. Frontend (React / TypeScript)

- TypeScript `strict` mode. No `any` without a comment explaining why.
- Structure by feature: `src/features/<area>/` (pages, components, hooks, api) plus shared `src/components/ui/` (shadcn) and `src/lib/`.
- API types are generated from the OpenAPI schema; never hand-written copies.
- Server data through TanStack Query; local UI state with React state. No global state library unless a phase report justifies it.
- Forms with React Hook Form + Zod; show server validation errors on the right fields.
- Components small and readable; extract when a file passes about 200 lines.
- Follow [05-design-system.md](05-design-system.md): tokens only, no hard-coded colours.
- Permissions: hide actions the user can't perform, but always rely on the API to enforce them.
- Lint with ESLint, format with Prettier, test with Vitest + Testing Library; Playwright for a few end-to-end smoke tests.

## 4. Security

Checklist basis: OWASP Top 10 and OWASP ASVS level 2.

| Area | Rule |
| --- | --- |
| Secrets | Never in git. Platform secrets in environment; tenant provider credentials encrypted in the database (`core` encryption helpers). Pre-commit secret scanning. |
| Authentication | Session cookies HttpOnly, Secure, SameSite=Lax; CSRF on; Argon2; 2FA for Owner/Admin; login lockout and rate limits. |
| Authorisation | Every API view declares permission classes; default is deny. Tests check each role. |
| Tenant isolation | `TenantModel` everywhere; RLS policy in the same migration that creates the table; isolation test for every new endpoint. |
| Input | Validate with serializers/forms; never build SQL with string formatting; escape output (Django templates do this by default). |
| Callbacks | Verify token/IP/signature; store raw; idempotent; confirm with provider before granting value (D-034). |
| Rate limits | Login, OTP, password reset, portal checkout, voucher redemption, public endpoints. |
| Headers | HSTS, CSP, X-Content-Type-Options, Referrer-Policy, frame protection (portal excepted where required). |
| Dependencies | Pinned with lock files; automated vulnerability scans in CI; update monthly. |
| Personal data | Minimum collection; masking in logs; export and erase via the data protection process; data stays in Kenya. |
| Audit | Money events, permission changes, credential views and admin actions always audited. |

## 5. Network engineering

Good practice drawn from Cisco, Huawei and MikroTik guidance, applied to RouterOS 7.

### AAA and RADIUS
- RADIUS per RFC 2865 (authentication), RFC 2866 (accounting), RFC 5176 (CoA/Disconnect, UDP 3799).
- A unique, random RADIUS secret per router (at least 32 characters); never a default or shared secret.
- RADIUS and CoA reachable only over the WireGuard tunnel; FreeRADIUS accepts only known `nas` entries.
- Interim accounting updates every 5 minutes (configurable) to balance accuracy and database load.
- Reply attributes we use: `Session-Timeout`, `Mikrotik-Rate-Limit`, `Mikrotik-Total-Limit` (data caps), `Framed-IP-Address` (static), `Framed-Pool` (PPPoE pools), `Mikrotik-Address-List` (suspension redirect).

### Management plane
- Management only over the tunnel. Disable `telnet`, `ftp`, `www`, and plain `api`; keep `api-ssl` bound to the tunnel address; restrict `winbox` and `ssh` to trusted addresses.
- Remove or disable the default `admin` user; create named users. The platform's API user gets only the policies it needs.
- NTP on every router; time zone Africa/Nairobi on the router for readable logs.
- Logging to the platform (remote syslog over the tunnel) for key events, phase 13.

### Addressing
- Management tunnels: `10.64.0.0/16`, one `/32` per router.
- Subscriber pools: RFC 1918 ranges, or `100.64.0.0/10` (RFC 6598) for CGNAT-style deployments. No overlaps within a tenant (validated in `network`).
- Document every pool's purpose (hotspot, PPPoE, static, management).

### Naming
- Routers: `<tenant-slug>-<site>-<role><n>`, e.g. `kahawa-gate-hs1` (hs = hotspot, pp = PPPoE, cr = core).
- Interfaces and bridges in generated configs use descriptive comments.

### Change management
- Every config we push is generated from a template in `infra/mikrotik/`, versioned in git, logged in the audit trail, and preceded by an automatic backup (phase 13.2).
- Generated scripts are idempotent: running twice leaves the same result.
- Changes are tested on MikroTik CHR in the lab before real routers.

### Resilience
- Paid users must stay online if the platform is briefly unreachable: session timeouts come from RADIUS at login, so an active session continues; routers list two RADIUS servers once phase 14.2 is done.

## 6. Testing

| Kind | Tool | When |
| --- | --- | --- |
| Unit | pytest | Every service function with logic |
| API | pytest + DRF test client | Every endpoint: success, validation error, each role, other tenant |
| Tenant isolation | pytest | Every new model and endpoint |
| Payment scenarios | Payment simulator | Duplicates, late, missing, out of order, wrong amount, concurrent |
| RADIUS | `radclient` in Docker | Accept/reject, attributes, accounting |
| Router | MikroTik CHR lab | Onboarding, login, disconnect, suspension |
| Frontend unit | Vitest + Testing Library | Hooks, forms, key components |
| End to end | Playwright | A few smoke flows per area |

Coverage targets: `payments` 95%, `radius` and `billing` 90%, other apps 80%.

Rules:
- Every bug fix comes with a test that fails before the fix.
- Tests use factories (factory_boy), not shared fixtures with hidden data.
- No real provider calls in CI; use recorded responses and the simulator.
- Tests must be deterministic: freeze time where time matters.

## 7. Git and reviews

- Branch per phase: `phase/<id>-<short-name>`. Agents working in parallel use sub-branches: `phase/<id>-<short-name>-be`, `-fe`.
- Commit messages: `<app>: <what changed>` in the imperative, e.g. `payments: retry STK query with backoff`.
- **The owner decides when to commit.** No commit, push, merge or tag happens until the owner explicitly says so. Until then, work stays uncommitted in the working tree.
- When told to commit: small, logical commits where practical, then push and confirm CI passes.
- Never commit `.env` files, credentials, database dumps, or router backups with secrets.
- Before the phase report: run the code review (and the security review for money, auth, network and callback code) and fix findings.
- Tags on merge: `v0.<stage>.<n>`; `v1.0.0` at M2.

## 8. Working with multiple agents

The lead session (the one talking to the owner) owns the phase. Extra agents are helpers.

### When to use them

| Use | Agent type | Access |
| --- | --- | --- |
| Backend and frontend of one phase at once | Builder agents | Write, each in its own git worktree |
| Independent phases at once (e.g. 1.x and 2.x), only if the owner agrees | Builder agents | Write, each in its own git worktree |
| Code and security review after building | Reviewer | Read-only |
| Researching provider docs or RouterOS behaviour | Researcher | Read-only |
| Writing extra tests for finished code | Test writer | Write, own worktree, only `tests/` folders |

### Rules

1. **Own worktree, own branch.** Every writing agent works in a separate git worktree (`isolation: "worktree"`). Two agents never share a working folder.
2. **Named ownership.** The task given to an agent lists exactly which folders it may change. Everything else is read-only for it.
3. **Lead-owned shared files.** Only the lead edits: `backend/config/**`, root `urls.py`, `compose*.yaml`, `pyproject.toml`/lock, `package.json`/lock, `CLAUDE.md`, `docs/04-decision-log.md`, `docs/STATUS.md`. Agents that need a change there describe it in their handback.
4. **Migrations.** Only one agent creates migrations for a given app in a phase. The lead fixes migration ordering when merging.
5. **Contract first.** Before parallel backend/frontend work, the lead writes the API contract (endpoints, request/response shapes) and commits the OpenAPI schema. Both sides build against it; changes go through the lead.
6. **Self-contained tasks.** Each agent gets: the goal, the files it owns, the relevant docs to read (this file, CLAUDE.md, the phase in 03), the tests that define "done", and what to return.
7. **Handback.** Agents return: what changed, files touched, test output, open issues. They never merge to `main` and never push.
   - Agents may commit locally on their own scratch branch `agent/<phase>-<task>` inside their worktree (owner-approved exception to the no-commit rule). Never pushed.
   - The lead integrates with `git merge --squash --no-commit agent/<...>`: the work lands uncommitted in the phase branch for the owner to review, then the scratch branch and worktree are deleted.
8. **Lead integrates.** The lead merges agent branches into the phase branch, runs the full test suite, fixes conflicts, then writes the phase report.
9. **No agent starts a new phase.** Only the owner's approval does.

## 9. Documentation

- Docs live in `docs/`. Update them in the same phase as the change.
- Decisions go in [04-decision-log.md](04-decision-log.md).
- Each phase ends with a report in `docs/phase-reports/` using [TEMPLATE.md](phase-reports/TEMPLATE.md).
- [STATUS.md](STATUS.md) always says what's done, what's in progress, and what's next, so any new session can pick up.
- Code comments explain *why*; the code explains *what*.
