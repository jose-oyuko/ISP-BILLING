# Delivery Plan: Workflow and All Phases

How the whole product gets built: one small phase at a time, each tested, reported and approved by the owner before the next starts. This file covers the entire project, from an empty repo to regional expansion.

Current progress is tracked in [STATUS.md](STATUS.md).

## 1. Workflow for every phase

```
 1. BRIEF     Lead posts: goal, scope, files/folders touched, out of scope, test plan.
              Small phases may start straight after the brief; if the brief raises a
              question, wait for the owner's answer.
 2. BUILD     On branch  phase/<id>-<short-name>   e.g. phase/1.2-radius
              Changes stay UNCOMMITTED until the owner says to commit.
 3. TEST      ruff + pytest (+ frontend lint/type-check/tests), pre-commit hooks and
              the Docker build pass locally.
              Manual checks listed in the phase are done (lab, screenshots).
 4. REPORT    docs/phase-reports/<id>-<short-name>.md  (use TEMPLATE.md)
              Includes real test output, screenshots for UI, gaps, decisions needed.
 5. STOP      Wait. The owner reviews. Change requests go back to BUILD.
 6. COMMIT    Only when the owner says so: commit, push, wait for GitHub CI to pass.
 7. MERGE     Only when the owner says so: merge to main, tag v0.<stage>.<n>,
              update STATUS.md. ("Approved, merge" covers steps 6 and 7.)
```

Rules:

- One phase at a time. Nothing from a later phase is built early.
- A phase should take 1 to 3 working sessions. If it grows, split it and tell the owner.
- `main` always works: it starts, and all tests pass.
- Every phase updates docs if it changes a decision, an API or a setup step.
- If a phase discovers that a decision in [04-decision-log.md](04-decision-log.md) is wrong, stop and propose a change; don't quietly work around it.

## 2. Stages and milestones

Phases are grouped into the business stages from the [business report](01-business-report.md).

| Stage | Phases | Milestone at the end |
| --- | --- | --- |
| **1. Foundations + MVP** | 0 – 8 | **M1: First pilot ISP live**: hotspot and PPPoE customers paying by M-Pesa and getting online automatically |
| **2. Public launch** | 9 – 14 | **M2: Open sign-up**: any Kenyan ISP can sign up, migrate, and be compliant (eTIMS, CA, ODPC) |
| **3. Growth** | 15 – 19 | **M3: Feature leader**: fibre, field ops, agents, more payment channels, public API |
| **4. Expand** | 20 – 22 | **M4: Regional**: more router brands, Uganda/Tanzania, white label |

## 3. Phase format

Each phase lists:

- **Goal**: one sentence.
- **Needs**: phases that must be done first.
- **BE**: backend work. **FE**: frontend work (dashboard unless stated). **Infra**: setup work.
- **Tests**: what is tested.
- **Done when**: the check the owner can see.

---

# Stage 1: Foundations + MVP

## Phase 0: Foundations

### 0.1 Repo and tooling
- **Goal:** an empty but runnable project with all quality tooling in place.
- **Needs:** nothing.
- **Infra:** repo layout (see architecture doc section 11); `compose.yaml` with PostgreSQL 16, Redis 7, Django web, Celery worker, Celery Beat; `.env.example`; `.gitignore`; `.editorconfig`.
- **BE:** Django project in `backend/config/` with split settings (base, dev, test, prod) read from environment; `/health` endpoint checking database and Redis; uv + `pyproject.toml`; ruff config; pytest + pytest-django + factory_boy; structured logging.
- **Tooling:** pre-commit (ruff, secret scan, trailing whitespace); GitHub Actions CI running lint and tests against a real PostgreSQL service; `Makefile` or `scripts/` with `up`, `test`, `lint`, `migrate`.
- **Docs:** `README.md` quick start on Windows + Docker Desktop.
- **Tests:** health endpoint test; settings refuse to start in prod without required secrets.
- **Done when:** `docker compose up` starts everything, `/health` returns OK, CI is green on GitHub.

### 0.2 `core`: tenant isolation base
- **Goal:** the safety net that keeps every ISP's data separate.
- **Needs:** 0.1.
- **BE:** `TenantModel` abstract base (UUID PK, `tenant` FK, `created_at`, `updated_at`); tenant context (contextvar) and middleware; database connection sets `app.tenant_id`; RLS policy helper used in migrations; `TenantManager`; restricted database role (D-046); minimal `Tenant` model (name, slug, status; the rest in 0.3); request IDs in logs; helpers: money (cents ↔ display), phone (normalise to `2547…`), field encryption (for provider secrets); standard API error format and exception handler; pagination defaults. *(Idempotency keys moved to phase 3.1.)*
- **Tests:** a temporary test model proves tenant A cannot read, update or delete tenant B's rows via the ORM **and** via raw SQL (RLS); helper unit tests.
- **Done when:** isolation tests pass, including the "forgot to filter" raw SQL case.

### 0.3 `tenants` + `accounts`: operators and staff login
- **Goal:** an ISP exists in the system and its staff can log in safely.
- **Needs:** 0.2.
- **BE:** extend `Tenant` (created minimal in 0.2) with KRA PIN, licence type, settings; custom `User` (email login, Argon2); `Membership` (user ↔ tenant ↔ role); roles and permission classes (Owner, Admin, Finance, Support, Technician, Read-only); session login/logout/me endpoints, CSRF endpoint; password reset by email; login rate limit and lockout; management command to create a tenant with an owner (self-signup comes in phase 12.2).
- **Tests:** login, logout, lockout, password reset, role permissions per endpoint, cross-tenant access denied.
- **Done when:** a tenant owner created by command can log in through the API and only sees their tenant.

### 0.4 `audit`: audit log
- **Goal:** a permanent record of who changed what.
- **Needs:** 0.3.
- **BE:** `AuditLog` (tenant, actor, action, object type/id, before, after, IP, user agent, time); `audit.record()` service; database-level protection (no UPDATE/DELETE grants or trigger); automatic logging of logins and staff changes; read-only API with filters.
- **Tests:** rows can't be modified or deleted; entries created for login and staff changes; tenant isolation.
- **Done when:** every login and staff change appears in the audit API and cannot be altered.

### 0.5 Design system and dashboard shell
- **Goal:** the dashboard's look, layout and login working end to end.
- **Needs:** 0.4 and owner's answer to Q1 (name, brand colour).
- **BE:** OpenAPI schema via drf-spectacular at `/api/schema/`; CORS/CSRF settings for local dev. (Serving the built dashboard in production moved to 8.1, D-066.)
- **FE:** `frontend/dashboard`: Vite + React + TypeScript (strict); Tailwind + shadcn/ui with our tokens (see [05-design-system.md](05-design-system.md)); generated API types; API client with CSRF handling and the standard error shape; TanStack Query; React Router; app layout (sidebar, top bar, tenant name, user menu); login, logout, forgot/reset password pages; empty placeholder pages for the main sections; ESLint + Prettier + `tsc` + Vitest in CI.
- **Tests:** frontend unit tests for API client and auth guard; one Playwright smoke test (log in, see the shell).
- **Done when:** owner logs in at `localhost`, sees the branded shell; screenshots in the report.

### 0.6 Staff management and two-factor login
- **Goal:** owners manage their team; admin accounts are protected by 2FA.
- **Needs:** 0.5.
- **BE:** invite staff by email, accept invite, change role, deactivate; TOTP 2FA setup, verify, backup codes, enforcement for Owner/Admin; all audited.
- **FE:** Settings → Team (list, invite, role change, deactivate); 2FA setup with QR code; 2FA step in login; audit log page (read-only table with filters).
- **Tests:** invite flow, role change permissions, 2FA required for owners, backup code single use.
- **Done when:** owner invites a staff member, who logs in; owner can't skip 2FA.

## Phase 1: Network and RADIUS

### 1.1 `network`: sites, routers and IP pools
- **Goal:** operators register their sites and MikroTik routers.
- **Needs:** 0.6.
- **BE:** `Site` (name, location, branch), `Router` (name following `<tenant>-<site>-<role><n>`, model, RouterOS version, services: hotspot/PPPoE, status), `IpPool` (CIDR, purpose, overlap validation per tenant); CRUD APIs with permissions.
- **FE:** Network → Sites, Routers (list, add, edit, archive), IP pools.
- **Tests:** validation (names, CIDR overlaps), permissions, tenant isolation.
- **Done when:** operator adds a site and a router in the dashboard.

### 1.2 `radius` + FreeRADIUS
- **Goal:** FreeRADIUS answers login requests from our database.
- **Needs:** 1.1.
- **Infra:** FreeRADIUS 3 container in Docker Compose; SQL module pointed at PostgreSQL; MikroTik dictionary; client definitions from the `nas` table (dynamic clients); separate database role for FreeRADIUS with access only to RADIUS tables.
- **BE:** unmanaged models for `nas`, `radcheck`, `radreply`, `radacct`, `radpostauth`; `sync_router_to_nas()`; `sync_subscription(sub)` writes credentials, `Session-Timeout`, `Mikrotik-Rate-Limit`, optional `Mikrotik-Total-Limit`; `revoke(sub)`; accounting import into our `Session` summary (Celery task).
- **Tests:** `radclient` in Docker: accept with correct password, reject wrong password, reject unknown user, reply attributes correct, accounting start/interim/stop recorded.
- **Done when:** a `radclient` request for a test user gets Access-Accept with the right speed and time.

### 1.3 Router onboarding over WireGuard
- **Goal:** a MikroTik joins the platform by pasting one line.
- **Needs:** 1.2. Owner has a MikroTik CHR lab VM or spare router.
- **Infra:** WireGuard hub container/host config; tunnel range `10.64.0.0/16`; firewall so only tunnel traffic reaches RADIUS and CoA.
- **BE:** key pair and tunnel IP allocation per router; unique RADIUS secret per router; one-time onboarding token (expires, single use); `.rsc` script template in `infra/mikrotik/` configuring WireGuard, `/radius` (hotspot + ppp, `src-address`), `/radius incoming` for CoA, NTP, management hardening (disable telnet/ftp/www/api, keep api-ssl on tunnel only, restrict Winbox), API user with least privilege; "call home" endpoint that verifies RouterOS 7.x and marks the router online.
- **FE:** "Add router" wizard: choose services → copy one-line command → live status "waiting for router…" → "connected".
- **Tests:** script rendering unit tests (snapshot); token expiry/single-use; lab run on CHR documented with screenshots.
- **Done when:** CHR in the lab runs the line and shows as online in the dashboard.

### 1.4 Router commands, health and CoA
- **Goal:** we can see routers and act on them remotely.
- **Needs:** 1.3.
- **BE:** `RouterCommand` queue with retries and backoff; RouterOS API-SSL client (`librouteros`) over the tunnel; commands: disconnect user, read active users, read resources (CPU, memory, uptime); CoA/Disconnect via RADIUS (`radius.services.disconnect()`, `change_speed()`); health check task every minute; router offline/online events.
- **FE:** router detail page: status, uptime, CPU, active users, "disconnect" action, command history.
- **Tests:** command state machine, retries, idempotency; lab: disconnect and speed change take effect.
- **Done when:** operator disconnects a lab user from the dashboard and changes their speed live.

## Phase 2: Customers and catalog

### 2.1 `customers`
- **Goal:** subscribers exist with clean, searchable records.
- **Needs:** 0.6.
- **BE:** `Customer` (account number unique per tenant, short and typeable e.g. `KN4821`; name; phone E.164; email; type hotspot/PPPoE/static; site; address; status; notes); `Device` (MAC, first/last seen); consent records (what, when, how); search; CSV export.
- **FE:** Customers list (search, filters), add/edit, customer detail page skeleton (tabs filled by later phases).
- **Tests:** phone normalisation, account number uniqueness, search, isolation.
- **Done when:** operator creates and finds customers quickly.

### 2.2 `catalog`
- **Goal:** operators define what they sell.
- **Needs:** 2.1.
- **BE:** `SpeedProfile` (MikroTik rate-limit string with validation, optional burst); `HotspotPackage` (price, duration, data cap, shared devices, visible on portal, sort order); `ServicePlan` for PPPoE/static (monthly price, speed profile, billing cycle); archive instead of delete.
- **FE:** Hotspot → Packages; Plans → PPPoE/Static plans; Speed profiles.
- **Tests:** rate-limit format validation, price in cents, archived items hidden from portal.
- **Done when:** operator creates "KES 20 · 1 hour · 2 Mbps" and a "KES 2,500 / month · 10 Mbps" plan.

## Phase 3: Payments

### 3.1 Payment pipeline and simulator
- **Goal:** the core money engine, proven without any real provider.
- **Needs:** 2.2.
- **BE:** idempotency-key helper (moved from 0.2); `PaymentChannel` (type, shortcode, encrypted credentials, callback token); `PaymentEvent` (raw, immutable); `Payment` (unique on channel + provider ref; state machine); `Allocation`; processing pipeline as Celery task with row locking; matching (D-032); events `payment_applied`, `payment_unmatched`, `payment_reversed`; a **payment simulator** (test fixtures + management command) that produces provider-shaped callbacks.
- **Tests:** duplicates ignored, out-of-order events, wrong amounts, unknown account, crash mid-processing then retry, concurrency (two workers, same payment).
- **Done when:** every simulator scenario passes; coverage ≥ 95% on the app.

### 3.2 M-Pesa STK Push (Daraja)
- **Goal:** we can request and confirm an M-Pesa payment.
- **Needs:** 3.1, owner's Daraja sandbox app, answer to Q7.
- **BE:** Daraja client (OAuth token caching, STK Push, STK Push Query); `Checkout` with idempotency key; callback endpoint with token + IP check; confirmation by query before activation; recovery schedule (D-033); result code mapping (cancelled, wrong PIN, timeout, insufficient funds).
- **Tests:** client tests with recorded sandbox responses; recovery schedule; fake callback rejected.
- **Done when:** a sandbox STK push completes and a `Payment` is applied; a "lost" callback is recovered by query.

### 3.3 Paybill and till (C2B) + unmatched inbox
- **Goal:** manual paybill/till payments land on the right customer.
- **Needs:** 3.2.
- **BE:** C2B register URL on channel setup; confirmation (and optional validation) endpoints; matching by account number then phone (handle masked phone numbers); unmatched inbox API: list, suggest customers, assign (audited).
- **FE:** Payments list (filters, receipt search, status), payment detail timeline (raw events → applied), Unmatched inbox with one-click assign.
- **Tests:** matching rules; assignment permissions and audit; sandbox C2B simulation.
- **Done when:** a sandbox paybill payment with a typo'd account number appears in the inbox and is assigned in one click.

### 3.4 Kopokopo channel
- **Goal:** operators on Kopokopo work the same way.
- **Needs:** 3.3.
- **BE:** Kopokopo client (OAuth, incoming payment / STK, webhook subscriptions); HMAC signature verification; mapping into the same pipeline.
- **FE:** Settings → Payment channels: add Daraja or Kopokopo, test with KES 1, show health.
- **Tests:** signature valid/invalid, sandbox flow, mapping.
- **Done when:** a Kopokopo sandbox payment flows through the same pipeline and pages.

### 3.5 Wallet, manual payments and reversals
- **Goal:** handle the real-world messy cases.
- **Needs:** 3.4.
- **BE:** `Wallet` + `WalletEntry` ledger; overpayment/underpayment to wallet; spend from wallet; manual (cash/bank) payment with reason and permission; reversal flow undoing allocations; all audited.
- **FE:** wallet tab on customer page; record cash payment dialog; reverse payment dialog (Finance/Owner only).
- **Tests:** ledger always balances; reversal undoes exactly what was applied; permissions.
- **Done when:** owner records cash, a payment is reversed, and balances stay correct.

### 3.6 Reconciliation
- **Goal:** prove every shilling on the provider side is in our system.
- **Needs:** 3.5.
- **BE:** nightly job per channel comparing provider records (Kopokopo transaction list; Daraja status checks for flagged items) with ours; `ReconciliationRun` + differences; alerts.
- **FE:** Payments → Reconciliation: daily totals, matched/missing/extra, drill-down.
- **Tests:** injected mismatches detected; job idempotent.
- **Done when:** a deliberately "lost" payment shows up as a difference and is resolved.

## Phase 4: Notifications

### 4.1 SMS notifications
- **Goal:** customers get receipts, codes and reminders by SMS.
- **Needs:** 3.6, answer to Q6.
- **BE:** provider interface + first provider (e.g. Africa's Talking); templates per tenant with defaults in English and Kiswahili; `notify(customer, template, context)` service; delivery log with status callbacks; retries; per-tenant sender ID; listens to `payment_applied` for receipts.
- **FE:** Settings → Messages: templates (edit with preview), SMS log.
- **Tests:** template rendering, retry on failure, no SMS sent twice for the same event.
- **Done when:** a simulated payment sends a receipt SMS in the provider sandbox.

## Phase 5: Hotspot

### 5.1 Captive portal pages
- **Goal:** a fast, branded portal subscribers see on joining Wi-Fi.
- **Needs:** 4.1.
- **BE:** server-rendered portal (`backend/templates/portal/`): package list, phone entry, waiting screen, success, failure, "already paid?" link; tenant identified by router; tenant branding (logo, colour, name, support phone); English/Kiswahili; MikroTik `login.html` redirect template in `infra/mikrotik/`.
- **FE:** Settings → Portal branding with live preview.
- **Tests:** page weight under 100 KB; renders on narrow screens; correct tenant/packages shown.
- **Done when:** portal screenshots on a phone-sized screen look right in both languages.

### 5.2 End-to-end hotspot purchase
- **Goal:** pay by M-Pesa and get online automatically.
- **Needs:** 5.1.
- **BE:** portal checkout → STK → `payment_applied` → access grant (subscription for the package) → `radius.sync_subscription` → portal polls status → auto-submit login to the router; MAC authentication for the device; walled garden for portal and payment domains in the onboarding script.
- **Tests:** full flow with simulator; lab test with a phone (or laptop) on the CHR hotspot using sandbox.
- **Done when:** in the lab, a device pays and is online within 30 seconds, without typing a code.

### 5.3 Returning users and random MAC
- **Goal:** paid users never get stuck.
- **Needs:** 5.2.
- **BE:** automatic re-login by MAC while the grant is valid; "Already paid?" by M-Pesa code or phone + SMS one-time code; move grant to a new MAC within the package's `shared_devices` limit; rate limits on code attempts.
- **Tests:** each case (same MAC, new random MAC, wrong code, too many attempts, device limit).
- **Done when:** in the lab, a device with a changed MAC gets back online with its M-Pesa code.

### 5.4 Vouchers and promo codes
- **Goal:** operators can sell offline and run offers.
- **Needs:** 5.3.
- **BE:** voucher batches (package, quantity, code format, expiry), single-use redemption on portal, printable sheets (PDF); promo codes (percentage/amount off, usage limits, dates).
- **FE:** Hotspot → Vouchers (generate, print, status), Promo codes.
- **Tests:** single use, expiry, concurrent redemption, promo limits.
- **Done when:** operator prints vouchers and one is redeemed on the portal.

## Phase 6: Billing (PPPoE and static)

### 6.1 Subscriptions and PPPoE provisioning
- **Goal:** PPPoE/static customers are on plans and can connect.
- **Needs:** 5.4 (and 1.4).
- **BE:** `Subscription` lifecycle (pending, active, grace, suspended, expired, cancelled) as an explicit state machine; assign plan to customer; PPPoE credentials generated and encrypted; static IP assignment from pools; plan change with proration rule; `radius.sync_subscription` on every change.
- **FE:** customer page → Subscription tab: assign plan, credentials (reveal with permission), change plan, history.
- **Tests:** every allowed/forbidden state transition; proration maths; lab PPPoE client connects at plan speed.
- **Done when:** a lab PPPoE client connects with generated credentials at the plan's speed.

### 6.2 Invoices and reminders
- **Goal:** monthly customers are invoiced and reminded automatically.
- **Needs:** 6.1.
- **BE:** `Invoice` + lines, numbering per tenant; daily Celery Beat job (00:15 EAT) creating invoices N days before renewal; payment allocation to oldest invoice first; reminder SMS with paybill + account number; invoice PDF.
- **FE:** Billing → Invoices (list, filters, detail, PDF); customer page → Invoices tab.
- **Tests:** invoice run idempotent (running twice creates nothing new); allocation order; reminder timing.
- **Done when:** an invoice run produces correct invoices and reminders for seeded customers.

### 6.3 Grace, suspension and restore
- **Goal:** unpaid customers are restricted automatically; paying restores them instantly.
- **Needs:** 6.2.
- **BE:** grace period per tenant/plan; suspension modes (reject, or restricted speed + redirect to "please pay" page via address list); CoA/disconnect on suspend and on payment; listens to `payment_applied` to restore.
- **FE:** suspension settings; suspended customers view; manual suspend/restore with reason.
- **Tests:** timings around midnight and month ends; restore within seconds of payment (simulator).
- **Done when:** in the lab, an unpaid PPPoE user is restricted, pays (sandbox), and is restored at full speed.

## Phase 7: Reports

### 7.1 Dashboard home
- **Goal:** the operator's daily overview.
- **Needs:** 6.3.
- **BE:** metrics endpoints: today/7d/30d revenue, payments count, active users (hotspot/PPPoE), unmatched count, routers online/offline, payment-to-connection time; cached and tenant-scoped.
- **FE:** Home: stat cards, revenue chart, alerts (unmatched payments, offline routers), recent payments.
- **Tests:** numbers match seeded data exactly.
- **Done when:** home page shows correct figures for seeded data; screenshots.

### 7.2 Reports and exports
- **Goal:** answers to "how is my business doing?"
- **Needs:** 7.1.
- **BE:** revenue by day/package/plan/site/channel; ARPU; churn; collections vs invoiced; router uptime; CSV export (background job for large exports).
- **FE:** Reports section with date range, filters, export.
- **Tests:** report maths; export matches on-screen totals.
- **Done when:** owner exports last month's revenue by package and it matches the dashboard.

## Phase 8: Pilot launch

### 8.1 Production environment
- **Goal:** the system runs on real servers in Kenya.
- **Needs:** 7.2, answer to Q4.
- **Infra:** 2 VMs; Docker Compose production files; the built dashboard served in production (moved from 0.5, D-066); Caddy sets (overwrites) `X-Forwarded-For` and `NUM_PROXIES=1`; separate database roles: migration owner vs runtime role with DML-only grants and no CREATEDB (D-046); Caddy with automatic TLS; WireGuard hub; firewall (only 443 and WireGuard public); separate database user per service; secrets in environment files outside git with strict permissions; deployment script with migrations and rollback.
- **Done when:** staging and production are reachable over HTTPS; a deploy and a rollback have been practised.

### 8.2 Backups and monitoring
- **Goal:** we find out about problems before customers do, and can recover.
- **Needs:** 8.1.
- **Infra:** PostgreSQL continuous WAL archiving + nightly base backups, encrypted, stored in a second Kenyan location; Sentry; metrics and alerts (payment backlog, unmatched growth, RADIUS errors/latency, router offline, disk, queue length); uptime checks.
- **Done when:** a restore drill succeeds into a fresh VM within 1 hour; a test alert reaches the owner's phone.

### 8.3 Security review and hardening
- **Goal:** safe enough for real money and real customer data.
- **Needs:** 8.2.
- **Work:** run code review and security review on the whole codebase; OWASP ASVS level 2 checklist; dependency and container scans; rate limits verified; headers (HSTS, CSP); admin site locked down; fix findings.
- **Done when:** checklist complete, no high or critical findings open.

### 8.4 Pilot onboarding and import
- **Goal:** the first real ISP running on the platform.
- **Needs:** 8.3.
- **BE:** CSV importer for customers and plans (validate, preview, then import); import of PPPoE secrets/hotspot users exported from MikroTik; onboarding checklist for operators.
- **FE:** Import wizard (upload → map columns → preview errors → import).
- **Done when:** **M1** — a pilot ISP's hotspot and PPPoE customers pay by M-Pesa and get online automatically for one full week with zero lost payments.

---

# Stage 2: Public launch

## Phase 9: Customer self-service portal

### 9.1 Portal shell and login
- **Goal:** subscribers have their own account page.
- **Needs:** M1.
- **BE:** subscriber auth: phone + SMS one-time code, short sessions, rate limits; customer-scoped API (`/api/v1/me/...`).
- **FE:** `frontend/customer-portal` (React, installable web app/PWA, English/Kiswahili, tenant branding).
- **Done when:** a subscriber logs in with their phone number.

### 9.2 Pay, balance and history
- **Goal:** subscribers pay and check their account without calling the ISP.
- **Needs:** 9.1.
- **BE/FE:** current plan and expiry, wallet balance, pay by STK, payment history, invoices and receipts download, data usage graph.
- **Done when:** a subscriber renews from their phone and sees the receipt.

### 9.3 Plan changes and requests
- **Goal:** subscribers upgrade or downgrade themselves.
- **Needs:** 9.2.
- **BE/FE:** request/perform plan change (with proration shown first), pause request, update contact details.
- **Done when:** a subscriber upgrades and gets the new speed immediately.

## Phase 10: Compliance

### 10.1 KRA eTIMS
- **Goal:** every invoice and receipt is reported to KRA automatically.
- **Needs:** 9.3, answer to Q2.
- **BE:** `compliance` app: eTIMS client (direct OSCU or partner API), per-tenant KRA settings, submission queue with retries, store KRA invoice number, QR and signature on the invoice; credit notes; failure alerts.
- **FE:** Settings → Tax (eTIMS); eTIMS status column on invoices; failed submissions view.
- **Done when:** invoices in the eTIMS sandbox carry a valid KRA number and QR on the PDF.

### 10.2 CA statutory returns
- **Goal:** one-click quarterly return for the Communications Authority.
- **Needs:** 10.1, answer to Q3.
- **BE/FE:** report of subscribers by technology/speed/location and revenue, in the CA's format; export.
- **Done when:** a pilot ISP confirms the export matches what CA asks for.

### 10.3 Data protection toolkit
- **Goal:** tenants comply with the Data Protection Act easily.
- **Needs:** 10.2, answer to Q5.
- **BE/FE:** consent capture on portal and sign-up; data subject requests (export, correct, erase by anonymising); retention jobs (e.g. delete old session logs per policy); processor agreement acceptance by tenant; breach log.
- **Done when:** a subscriber data export and an erasure request both complete and are audited.

## Phase 11: Support and messaging

### 11.1 Support tickets
- **BE/FE:** tickets from dashboard and customer portal, assignment, statuses, SMS updates, internal notes.
- **Done when:** a subscriber opens a ticket and the operator resolves it.

### 11.2 Outage broadcasts
- **BE/FE:** broadcast by site/router/plan via SMS; optional automatic message when a router goes offline for N minutes.
- **Done when:** an outage message reaches all customers of one site.

### 11.3 WhatsApp notifications
- **BE/FE:** WhatsApp Business Cloud API as a second channel; approved templates; fallback to SMS.
- **Done when:** receipts and reminders go out on WhatsApp with SMS fallback.

## Phase 12: Platform business

### 12.1 Platform super-admin console
- **Goal:** we can run and support the platform.
- **BE/FE:** platform staff area: tenant list and health, suspend/reactivate tenant, "view as tenant" with mandatory reason and audit, system metrics.
- **Done when:** support can investigate a tenant's issue without database access.

### 12.2 Self-signup and onboarding wizard
- **BE/FE:** public sign-up (email + phone verification), trial/Starter plan, guided setup: business details → router → payment channel → first package → test purchase.
- **Done when:** a new ISP signs up and sells its first package without our help.

### 12.3 Platform billing of tenants
- **Goal:** we get paid (D-003).
- **BE/FE:** monthly usage calculation (hotspot revenue, active PPPoE/static users), invoice to tenant, pay by M-Pesa to **our** paybill, reminders, grace and restricted mode for non-payment; our own eTIMS invoices.
- **Done when:** tenants receive correct monthly bills and can pay them.

### 12.4 Migration importer
- **BE/FE:** importers for ISPman and Centipid exports and MikroTik user lists; dry run with error report; rollback of a failed import.
- **Done when:** a sample export from each source imports cleanly.

### 12.5 Multi-branch
- **BE/FE:** branches within a tenant; staff limited to branches; reports per branch.
- **Done when:** a branch manager only sees their branch.

### 12.6 Public reliability page
- **BE/FE:** public status page: uptime and median payment-to-connection time.
- **Done when:** the page shows live figures.

## Phase 13: Network operations

### 13.1 Router monitoring
- **BE/FE:** interface traffic graphs, CPU/memory history, alerts by SMS/WhatsApp, maintenance windows.
- **Done when:** an operator gets an alert when a lab router goes down and back up.

### 13.2 Config backups and templates
- **BE/FE:** scheduled RouterOS backups/exports, diff between versions, restore guidance; config templates (hotspot, PPPoE server) pushed through the command queue with automatic backup before change.
- **Done when:** a config change is pushed, backed up and visible as a diff.

## Phase 14: Launch hardening

### 14.1 Database resilience
- **Infra:** PostgreSQL streaming replica, tested failover, `radacct` partitioning by month and archival.

### 14.2 RADIUS pair
- **Infra:** second FreeRADIUS server in a different location; routers configured with both; failover test.

### 14.3 Load testing
- **Work:** test against NFR targets (100 RADIUS req/s, 20 payments/s, 150k subscribers of seeded data); fix bottlenecks.

### 14.4 External penetration test
- **Work:** independent pen test, fix findings.
- **Done when (whole Stage 2):** **M2** — open sign-up live, eTIMS working, pen test passed.

---

# Stage 3: Growth

## Phase 15: Fibre tools
- **15.1 OLT integration:** SNMP read of OLTs (start with the most common brands in Kenya), ONU status and optical signal per customer, alerts on low signal.
- **15.2 TR-069 (ACS):** manage customer routers (Wi-Fi name/password changes, reboot, firmware) via a TR-069 server such as GenieACS.
- **15.3 Fibre map:** sites, splitters, customers on a map; coverage check for new sign-ups.

## Phase 16: Field operations
- **16.1 Installations and jobs:** job cards, scheduling, assignment to technicians.
- **16.2 Technician app:** mobile web app: job list, photos, GPS check-in, customer signature, activation on completion.
- **16.3 Inventory:** routers, ONUs, cables; stock per store; equipment issued to customers.
- **16.4 Expenses:** simple expense recording per site/branch for profit reports.

## Phase 17: Sales channels
- **17.1 Agent voucher sales:** agents hold voucher stock or a float, sell by STK on behalf of customers, commission tracking and statements.
- **17.2 Leads and sales pipeline:** leads from coverage checks and sign-up forms, follow-ups, conversion reports.
- **17.3 Loyalty and referrals:** referral credits, loyalty bonuses on renewals.

## Phase 18: More payment channels
- **18.1 Airtel Money.**
- **18.2 Cards** via a local processor (e.g. Paystack or Pesapal).
- **18.3 Bank transfers** with statement upload and matching.
- **18.4 USSD:** pay and check balance on feature phones (via a USSD aggregator).

## Phase 19: Public API and webhooks
- **19.1 API tokens and scopes** for tenant integrations; rate limits; audit.
- **19.2 Outbound webhooks:** payment applied, subscription changed, etc., signed with HMAC, with retries and a delivery log.
- **19.3 Developer docs** generated from the OpenAPI schema.
- **Done when (whole Stage 3):** **M3** — 200 paying ISPs target (business gate), features ahead of competitors.

---

# Stage 4: Expand

## Phase 20: More router brands
- **20.1 Vendor driver interface:** refactor router-facing code behind a driver per vendor (MikroTik first).
- **20.2 TP-Link Omada**, **20.3 Ruijie**, **20.4 UniFi** (hotspot/RADIUS where supported).

## Phase 21: Regional expansion
- **21.1 Multi-currency and country settings:** currency per tenant, country tax rules, phone formats.
- **21.2 MTN MoMo and Airtel Money (Uganda, Tanzania).**
- **21.3 Translations** beyond English and Kiswahili where needed.

## Phase 22: White label and enterprise
- **22.1 Custom domains and full white label** for dashboard, portal and SMS.
- **22.2 Dedicated hosting option** for enterprise tenants.
- **22.3 SLA reporting** and enterprise contract features.
- **Done when:** **M4** — first regional and enterprise customers live.

---

## 4. Dependencies at a glance

```
0.1 → 0.2 → 0.3 → 0.4 → 0.5 → 0.6
                                 ├→ 1.1 → 1.2 → 1.3 → 1.4 ─────────────┐
                                 └→ 2.1 → 2.2 → 3.1 → … → 3.6 → 4.1     │
                                                               ↓         │
                                                5.1 → 5.2 → 5.3 → 5.4 ←──┘
                                                               ↓
                                                6.1 → 6.2 → 6.3 → 7.1 → 7.2 → 8.x → M1
```

Phases 1.x and 2.x can run in parallel with separate agents (see [06-engineering-standards.md](06-engineering-standards.md) section 8) if the owner wants; by default they run one after the other.
