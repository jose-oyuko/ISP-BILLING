# Decision Log

Every significant decision, why it was made, and what it rules out. Agents must follow these decisions. To change one, propose it to the project owner first; if approved, mark the old entry **Superseded by D-xxx** and add a new entry. Never edit history silently.

Status values: **Accepted**, **Superseded**, **Proposed** (waiting for the owner).

---

## Product and business

### D-001 Multi-tenant SaaS for Kenyan ISPs
**Accepted · 2026-12-07**
One platform serves many ISPs ("tenants"). Each tenant sees only its own data. Benchmarked against ISPman and Centipid.
*Why:* one system to run and upgrade; matches how competitors sell.
*Rules out:* separate installs per ISP (except a possible Enterprise dedicated option much later, phase 22).

### D-002 Positioning: "Never lose a shilling, never fail an audit"
**Accepted · 2026-12-07**
We compete on payment-to-connection reliability and Kenyan compliance (KRA eTIMS, CA returns, Data Protection Act).
*Consequence:* the payments, radius and compliance apps get the highest quality bar.

### D-003 Pricing model for tenants
**Accepted · 2026-12-07**
Starter free (up to 10 PPPoE/static users and KES 5,000 hotspot revenue a month). Growth: 3% of hotspot revenue capped at KES 15,000, plus KES 15 per active PPPoE/static user, minimum KES 500. Business: KES 25,000 flat up to 1,500 users, then KES 12 per user. Enterprise: custom.
See [01-business-report.md](01-business-report.md).

### D-004 We never hold customer money
**Accepted · 2026-12-07**
Each tenant connects its own paybill, till or Kopokopo account. Money goes straight to the tenant. We only observe and act on payments.
*Why:* avoids needing a Central Bank payment licence; builds trust.
*Rules out:* a shared platform paybill that pays tenants out.

### D-005 Old repo is reference only
**Accepted · 2026-12-07, updated 2026-12-08**
`github.com/jose-oyuko/mikrotik` is used for ideas and code patterns (portal, vouchers, command queue). Its git history is not copied. Its old Kopokopo keys are no longer in use (owner confirmed 2026-12-08), so no rotation is needed, but no code or secrets are copied from it unreviewed.

---

## Architecture

### D-010 Backend: Django 5 + Django REST Framework, Python 3.12
**Accepted · 2026-12-07**
*Why:* matches the reference repo and the owner's skills; batteries included (admin, auth, ORM, migrations).

### D-011 Shape: modular monolith
**Accepted · 2026-12-07**
One Django project, one database, about 15 apps, deployed as one unit (web + Celery workers + Celery Beat), plus FreeRADIUS.
*Why:* solo developer; microservices would add cost with no benefit at our size.

### D-012 App layers and dependency direction
**Accepted · 2026-12-07**

```
Layer 4  Insight      reports  compliance  support
Layer 3  Money        billing  payments
Layer 2  Product      hotspot  catalog  customers
Layer 1  Network      radius  network
Layer 0  Foundation   core  tenants  accounts  audit  notifications
```

An app may import from its own layer's lower neighbours and from lower layers. It must never import from a higher layer. Within layer 3, `billing` may call `payments`, not the reverse. Within layer 2, `hotspot` may call `catalog` and `customers`. Within layer 1, `radius` may call `network`.

### D-013 How apps talk to each other
**Accepted · 2026-12-07**
1. **Service functions** (`<app>/services.py`) for calls downward. Never write to another app's models directly.
2. **Events** for news travelling upward or sideways: Django signals defined in `<app>/events.py`, sent only after the database transaction commits (`transaction.on_commit`). Example: `payments` sends `payment_applied`; `billing`, `notifications` and `compliance` listen. **Exception (D-063):** events the audit log records are sent synchronously, inside the transaction.
3. **Celery tasks** for anything slow, external, scheduled, or retried.
4. **Shared database tables** only for FreeRADIUS (`radcheck`, `radreply`, `radacct`, `nas`), written only by the `radius` app.

### D-014 Database: PostgreSQL 16
**Accepted · 2026-12-07**
One cluster, shared schema. Redis 7 for Celery broker and cache only (never the only copy of business data).

### D-015 Tenant isolation: `tenant_id` + Row-Level Security
**Accepted · 2026-12-07**
Every tenant-owned table inherits `core.TenantModel` (a `tenant` foreign key). Middleware sets the current tenant on the database connection; PostgreSQL RLS policies block rows from other tenants even if a query forgets to filter. Platform-level tables (tenants list, platform billing) are separate and only reachable by platform staff.
*Rules out:* schema-per-tenant and database-per-tenant.

**Implementation (phase 0.2):** the current tenant lives in a context variable (`apps.core.tenancy`). Our database backend (`ENGINE = "apps.core.db"`) copies it into the connection settings `app.tenant_id` / `app.bypass_rls` before queries, re-sending after any rollback. The policy fails closed: no tenant selected means no rows. `unscoped()` is the only way to see all tenants and is for platform-level code only. `TenantManager` raises `NoTenantSelected` instead of returning silently empty results.

### D-046 Database roles
**Accepted · 2026-12-08** (phase 0.2)
The app connects as a restricted role (`NOSUPERUSER NOBYPASSRLS`, owner of its tables, `CREATEDB` for the test database). PostgreSQL superusers and BYPASSRLS roles ignore RLS entirely, so the superuser is used only to create that role (`infra/postgres/init/`). A system check (`core.E001`, run by `migrate`) refuses a role that could bypass RLS.
- **No transaction-mode connection pooler** (e.g. PgBouncer `pool_mode=transaction`): tenant settings are per session, so a transaction pooler could hand one tenant's settings to another client. Session pooling or none.
- **Server-side cursors disabled** (`DISABLE_SERVER_SIDE_CURSORS`): they re-read the tenant setting on every fetch.
- **Planned hardening (phase 8.1/8.3):** in production, migrations run as a separate owner role; the runtime role gets only SELECT/INSERT/UPDATE/DELETE (so even SQL injection can't `ALTER TABLE ... DISABLE ROW LEVEL SECURITY`) and no CREATEDB; consider a dedicated BYPASSRLS role for platform jobs instead of the `app.bypass_rls` setting.

### D-016 Primary keys
**Accepted · 2026-12-08**
UUID (v4) primary keys on all business models. Human-friendly numbers (customer account numbers like `KN4821`, invoice numbers) are separate fields.
*Why:* IDs in URLs cannot be guessed or counted; simple and consistent.

### D-017 Background jobs: Celery + Redis, Celery Beat for schedules
**Accepted · 2026-12-07**
All tasks are idempotent and safe to retry. Times scheduled in EAT.

### D-018 Network AAA: FreeRADIUS 3 with the SQL module (pull model)
**Accepted · 2026-12-07**
Routers ask RADIUS whether a user may connect. Payment results become `radcheck`/`radreply` rows. CoA/Disconnect (RFC 5176, UDP 3799) for immediate changes.
*Why:* logins never depend on us reaching the router.
*Rules out:* logging users in by pushing RouterOS API commands (the old repo's method).

### D-019 Router link: WireGuard tunnel per router, RouterOS 7.x only
**Accepted · 2026-12-07**
Each router gets a WireGuard peer and a `/32` from `10.64.0.0/16`. RADIUS, CoA and RouterOS API (API-SSL, `librouteros`) run over the tunnel only. Onboarding is a one-line `/tool fetch` + `/import`.
*Rules out:* RouterOS 6 support; routers exposed on public IPs.

### D-020 Router commands queue
**Accepted · 2026-12-07**
`network.RouterCommand` (queued → sent → done/failed, attempts, last_error) for disconnects, live stats, backups and config changes. Never used for normal logins (see D-018).

### D-021 Captive portal is server-rendered
**Accepted · 2026-12-07**
Plain Django templates, minimal CSS and a small amount of vanilla JavaScript; total page weight under 100 KB.
*Why:* must load fast on cheap phones behind a walled garden.

### D-022 Frontend: React + Vite + TypeScript
**Accepted · 2026-12-07**
Two apps: `frontend/dashboard` (operators) and later `frontend/customer-portal` (subscribers). Libraries: Tailwind CSS, shadcn/ui (Radix), TanStack Query, TanStack Table, React Router, React Hook Form + Zod, Recharts. Package manager: npm.

### D-023 API style
**Accepted · 2026-12-08**
REST under `/api/v1/`. OpenAPI schema generated by drf-spectacular. The frontend generates TypeScript types from the schema (openapi-typescript); no hand-written duplicate types. Lists are paginated. Errors use one consistent JSON shape: `{"error": {"code": "...", "message": "...", "fields": {...}}}`.

### D-024 Authentication
**Accepted · 2026-12-08**
Staff: Django session cookies (HttpOnly, Secure, SameSite=Lax) with CSRF protection; the dashboard is served from the same site as the API. Passwords hashed with Argon2. TOTP two-factor login (required for Owner and Admin roles). No auth tokens in browser local storage. API tokens only for machine integrations (later, phase 19).
Subscribers (customer portal): phone number + SMS one-time code.

**Implementation (phase 0.3):** login sets a session; `TenantMiddleware` re-checks the user's membership on every request and runs the request in that ISP's tenant context. Login, password reset and select-ISP endpoints are CSRF-protected even before login. Brute force, enforced in the authentication backend so every login path is covered: 10 login requests per minute per IP; per email + IP, 5 attempts per 15 minutes; per email from any IP, 50 attempts per 15 minutes (so an attacker on one IP can't lock the real user out). Attempts are counted before the password check. Unknown emails behave identically. Password reset emails are sent by a Celery task (no timing or error differences); links last 1 hour, work once, and the reset ends all sessions and lifts the lock. The Django admin site is not exposed (our console is phase 12.1). Production must set `NUM_PROXIES`, and the proxy must overwrite `X-Forwarded-For`.

### D-047 Users and memberships
**Accepted · 2026-12-08** (phase 0.3)
`User` is platform-level (email login, case-insensitive). A `Membership` links a user to an ISP with one role and is tenant-owned (RLS). One person can work for several ISPs and chooses one after login; with exactly one, it's selected automatically. Our own team are `is_staff` users without memberships. Endpoints check named capabilities (`Can("tenant.update")`) mapped to roles in `apps/accounts/roles.py`, never roles directly.

### D-063 Audit log: written in the same transaction, append-only
**Accepted · 2026-12-08** (phase 0.4, owner's choice; amends D-013 for audit)
- **Same transaction.** Events that the audit log records are sent synchronously, inside the transaction that makes the change. The audit receiver lets errors propagate, so a change and its audit entry are saved together or not at all. Other listeners still use after-commit events (D-013).
- **Append-only.** Entries are never changed or deleted (D-044). PostgreSQL triggers refuse UPDATE and DELETE, and refuse TRUNCATE unless the log is already empty (Django's test runner empties tables after real-transaction tests). The model and queryset refuse too, so mistakes fail early. Tenants and users with audit entries can't be deleted. Until the runtime/migration role split (D-046, phases 8.1/8.3), the app's role owns the table and could drop the triggers, so the guard stops mistakes, not a compromised app.
- **Who sees what.** Entries belong to an ISP and are protected by RLS like tenant data. Security events with no ISP (a failed login for an unknown email, a login by platform staff) have an empty tenant and are visible only to platform code (`unscoped()`). A login, failed login or password reset by a staff member who hasn't chosen an ISP yet is recorded for each ISP they work in. The time is always set when the entry is saved; callers can't choose it. The typed email of an unknown account isn't stored, because people sometimes type a password into that box.
- **Content.** Each entry holds the ISP, actor, action (`auth.login`, `staff.added`, `tenant.updated`...), object, before/after (changed fields only), details, IP, user agent and request ID. Keys that look secret (password, token, secret, otp, api_key...) are always redacted.
- **Access.** `GET /api/v1/audit` (capability `audit.view`: owners and admins), read-only, newest first, with filters.

### D-025 Staff roles
**Accepted · 2026-12-07**
Owner, Admin, Finance, Support, Technician, Read-only. Permissions are checked in the API on every endpoint, not only hidden in the UI.

### D-067 Two-factor login
**Accepted · 2026-12-09** (phase 0.6; implements the 2FA part of D-024)
- **Who.** Required for Owners and Admins (`TWO_FACTOR_ROLES` in `roles.py`) and for platform staff (`is_staff`). Anyone else may turn it on from the Security page. It belongs to the person, not the ISP: one setup protects every ISP they work for.
- **Until it's on,** the API refuses everything except their session, setup and logout with `two_factor_setup_required` (403), and the dashboard sends them to the setup page.
- **How.** TOTP (RFC 6238, 6 digits, 30 seconds, one step of clock drift either way) with any authenticator app, via pyotp. The setup QR code is drawn on the server (segno, SVG) so the secret never goes to a third-party service. The secret is stored encrypted (`EncryptedTextField`). Each code works once: the last used time step is saved, and older or equal steps are refused.
- **Login is two steps.** The password step answers `next_step: "two_factor"` and keeps a pending login in the (new) session for 5 minutes. The code step completes it. Wrong codes count towards the same kind of lockout as passwords (key `2fa:<email>`) and are audited as failed logins.
- **Backup codes.** 10 one-time codes (`xxxxx-xxxxx`), shown once, stored as SHA-256 hashes. A new set (needs a current app code) replaces the old one. Logins with a backup code are marked in the audit log.
- **Lost phone.** An Owner (or an Admin, for non-owners) can reset another person's two-factor login: the old secret and unused backup codes stop working, and the person sets it up again at their next login. Only for people who work for that ISP alone and aren't platform staff, because one ISP mustn't be able to weaken someone's login to other ISPs. Those cases go to platform support (console, phase 12.1).
- **Demo accounts.** `create_demo_users` (DEBUG only) accepts `DEMO_TOTP_SECRET` so the end-to-end tests can work out codes. Without it, demo accounts set up 2FA at first login like everyone else.

### D-068 Managing the team
**Accepted · 2026-12-09** (phase 0.6)
- **Invitations.** Owners and Admins invite by email with a role (capability `staff.manage`). A background task makes the link's secret and emails it; only its hash is stored. Links last 7 days and work once. Resending makes a new link and retires the old one; invitations can be cancelled. The link is looked up and accepted with POST (the secret stays out of server logs). New people choose their name and password; people who already have an account confirm with their password (same lockout as login) and nothing about their account changes. Accepting a link from a suspended ISP fails.
- **Rules, enforced by the API.** Only Owners invite, change, deactivate or reset Owners; Admins manage everyone else. Nobody changes their own role or access. An ISP always keeps at least one active Owner. People are deactivated, never deleted (D-044); reactivating or re-inviting brings them back.
- **Audit.** Invitations sent, resent and cancelled; people added and changed; two-factor turned on, reset and new backup codes: all recorded (D-063).

---

## Money and payments

### D-030 Money as integer cents
**Accepted · 2026-12-07**
All amounts are `amount_cents` integers in KES (KES 20 = `2000`). No floats, ever. Currency stored alongside for future regional expansion (phase 21).

### D-031 Payment pipeline
**Accepted · 2026-12-07**
Receive → save raw `PaymentEvent` → reply OK fast → Celery processes → normalise to `Payment` (unique on channel + provider receipt) → match → allocate → send `payment_applied`. States: received, matched, applied, unmatched, assigned, reversed.
See [02-technical-requirements-architecture.md](02-technical-requirements-architecture.md) section 6.

### D-032 Payment matching order
**Accepted · 2026-12-07**
1. STK request ID → our `Checkout`. 2. Account number → `Customer`. 3. Phone number → `Customer`. 4. Otherwise the Unmatched inbox. Wrong amounts go to the customer's wallet; never dropped.

### D-033 Missed-callback recovery
**Accepted · 2026-12-07**
STK Push Query at 20 s, 45 s, 90 s, 5 min, then hourly for 24 h. Nightly reconciliation against provider records.

### D-034 Callback verification
**Accepted · 2026-12-07**
Daraja (unsigned): secret token per channel in the callback URL, Safaricom source IP allow-list, and STK results confirmed by query before activation. Kopokopo: verify `X-KopoKopo-Signature` HMAC.

### D-035 Wallet is a ledger
**Accepted · 2026-12-07**
Wallet balance is the sum of immutable `WalletEntry` rows. Corrections are new entries, never edits.

---

## Infrastructure and operations

### D-040 Hosting in Kenya
**Accepted · 2026-12-07**
Kenyan data centre or cloud. Provider to be chosen (open question Q4).

### D-041 Deployment: Docker Compose, then grow
**Accepted · 2026-12-07**
Pilot: 2 VMs with Docker Compose, Caddy for TLS. Later stages split services across VMs (see architecture doc section 10). Local development uses the same Docker Compose services (Docker Desktop with WSL2 on the owner's Windows machine).

### D-042 Tooling
**Accepted · 2026-12-08**
Python dependencies with uv (`pyproject.toml` + lock file). Lint and format with ruff. Tests with pytest + factory_boy. pre-commit hooks including secret scanning. GitHub Actions CI. Sentry for errors. Structured JSON logs.

### D-043 Time and locale
**Accepted · 2026-12-08**
Store times in UTC (`USE_TZ=True`), display in Africa/Nairobi (EAT). Phones stored as E.164 digits (`254712345678`), shown as `0712 345 678`. English and Kiswahili for anything a subscriber sees.

### D-044 No hard deletes of business records
**Accepted · 2026-12-08**
Customers, plans, routers and similar records are archived (status field), not deleted. Money records and audit logs are never deleted. Personal data is erased only through the data protection process (phase 10.3), which anonymises rather than breaks money history.

### D-045 Local stack layout and ports
**Accepted · 2026-12-08** (phase 0.1)
The development stack is `compose.yaml` at the repo root (so plain `docker compose` works without flags), not `infra/docker-compose.yml`. Host ports are set in `.env`: web `8010`, PostgreSQL `15432`; Redis is not exposed. The owner's machine already uses 5432, 5433, 6379 and 8000. Django 5.2 (LTS, supported to April 2028) is the pinned Django line.

---

## Design

### D-050 Dashboard design direction A: "Calm fintech"
**Accepted · 2026-12-08**
White background, one strong brand colour, large clear numbers, generous spacing; inspired by Stripe Dashboard and Mercury. Light theme first; dark theme later. Details in [05-design-system.md](05-design-system.md).

### D-051 Captive portal style
**Accepted · 2026-12-08**
Tenant's logo and brand colour on white, big package cards ("KES 20 · 1 hour"), English/Kiswahili switch, system fonts.

### D-064 Product name is a platform setting
**Accepted · 2026-12-08** (phase 0.5, owner's answer to Q1)
The owner will choose the product name later, so it isn't hard-coded. It lives in a single-row `core.PlatformSettings` table (default "ISP Billing"). Anyone can read it (`GET /api/v1/branding`, needed by the login page); only platform staff (`User.is_staff`) can change it (`PATCH`, and from the dashboard's Platform → Branding page). Every change is audited as a platform-only entry. The dashboard, browser tab titles and emails use it.

### D-065 Brand palette: Stripe-inspired
**Accepted · 2026-12-08** (phase 0.5, owner's answer to Q1)
Primary `#635BFF` (purple), text `#0A2540` (navy), secondary text `#425466`, panels `#F6F9FC`, borders `#E3E8EE`. Status colours were darkened slightly so text on white passes WCAG AA. Only the colours are borrowed: no Stripe name, logo, fonts or assets. Tokens are in [05-design-system.md](05-design-system.md) and `frontend/dashboard/src/index.css`.

### D-066 Dashboard development setup
**Accepted · 2026-12-08** (phase 0.5)
- In development, Vite serves the dashboard at `http://localhost:5173` (the `dashboard` Compose service) and passes `/api` to Django, keeping the browser's Host header. The browser sees one site, so session cookies and CSRF work as in production, and no CORS settings are needed.
- `backend/openapi.yaml` (from drf-spectacular) is committed. It is the API contract the dashboard's TypeScript types are generated from (`npm run api:types`); tests and CI fail if either is out of date. The schema is browsable at `/api/schema/` only when DEBUG is on.
- TypeScript stays on 5.9 until openapi-typescript supports 6+.
- Serving the built dashboard in production moves to phase 8.1, with the production Docker and Caddy setup.

---

## Ways of working

### D-060 Phase-gated delivery
**Accepted · 2026-12-08**
One phase at a time: brief → build on a branch → test → written report → owner approval → merge. No work from later phases. See [03-delivery-plan.md](03-delivery-plan.md).

### D-061 Multi-agent work
**Accepted · 2026-12-08**
A lead session builds and integrates. Extra agents only for clearly separable work, each in its own git worktree with named folder ownership. Only the lead merges and only after the full test suite passes.
Timing (2026-12-08): phases 0.2–0.4 single builder + read-only reviewer; 0.5–0.6 backend/frontend split after the API contract; after 0.6 two parallel tracks (A: network/RADIUS 1.x; B: customers/catalog 2.x then payments 3.x); payments uses one builder plus a test-writer and security review.

### D-062 Owner controls commits
**Accepted · 2026-12-08**
No commit, push, merge or tag without the owner's explicit instruction. Exception: agents may commit on local, never-pushed scratch branches inside their worktrees; the lead squashes their work into the phase branch uncommitted. See [06-engineering-standards.md](06-engineering-standards.md) section 8.

---

## Open questions (need the owner's decision)

| # | Question | Needed by |
| --- | --- | --- |
| Q2 | eTIMS: become a KRA-certified integrator, or partner with one? | Phase 10.1 |
| Q3 | CA quarterly return template and exact fields | Phase 10.2 |
| Q4 | Hosting provider in Kenya | Phase 8.1 |
| Q5 | Data retention periods (legal advice) | Phase 10.3 |
| Q6 | SMS provider and sender ID | Phase 4.1 |
| Q7 | Default payment channel for small operators: Daraja direct or Kopokopo? | Phase 3.2 |
