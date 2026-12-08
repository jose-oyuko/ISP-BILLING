# Technical Requirements & Architecture

As of 7 December 2026 · Companion to [01-business-report.md](01-business-report.md)

## 1. Decisions

Summary only. The full, binding list is in [04-decision-log.md](04-decision-log.md).

| Area | Decision | Reason |
| --- | --- | --- |
| Backend | Django 5 + Django REST Framework | Reuses the `jose-oyuko/mikrotik` code (portal, vouchers, command queue) |
| Frontend | React (Vite + TypeScript) single-page apps: operator dashboard, customer portal | API-first; a mobile app can reuse the same API later |
| Captive portal | Server-rendered Django page, no SPA | Must load fast on cheap phones behind a walled garden |
| Shape | Modular monolith: one Django project, one database, separate apps per domain | One developer; no microservice overhead |
| Jobs | Celery + Redis (Celery Beat for schedules) | Billing runs, payment recovery, notifications, router tasks |
| Database | PostgreSQL 16 (one cluster, shared schema, `tenant_id` on every row + row-level security) | Scales to thousands of operators; RLS is a safety net against data leaks |
| Network AAA | FreeRADIUS 3 with the SQL module reading PostgreSQL | Industry standard for MikroTik PPPoE and hotspot |
| Router link | WireGuard tunnel from every router to our hub, RouterOS API over the tunnel | Works behind NAT and CGNAT; no public IPs on routers |
| Hosting | Kenyan data centre or cloud region | Data Protection Act; low latency to routers |
| Team | Solo developer working with Claude | Favour simple, boring, well-documented tools |

## 2. Design principles

1. **Money first.** No payment may be lost, applied twice, or left unapplied without a person seeing it. Every payment event is stored raw before it is processed.
2. **Pull, don't push, where possible.** Routers ask RADIUS "may this user in?" instead of us pushing users to routers. Pushing (API commands) is used only for configuration and kicking users.
3. **Idempotent everything.** Callbacks, jobs and router commands can run twice safely.
4. **Tenant isolation by default.** Every query is scoped to a tenant; PostgreSQL RLS blocks cross-tenant reads even if code forgets.
5. **Secrets never in code.** Platform secrets in environment or a vault; operator credentials (Daraja, Kopokopo, SMS) encrypted per tenant in the database.
6. **Observable.** Every payment and every session has a timeline an operator and our support can read.

## 3. System context

```mermaid
flowchart LR
    subgraph People
        SUB[Subscriber<br/>phone / laptop]
        OPS[Operator staff]
        US[Our support team]
    end
    subgraph Platform[ISP Billing Platform]
        API[Django API + Admin]
        CP[Captive portal]
        SPA[React apps<br/>dashboard, customer portal]
        WRK[Celery workers]
        RAD[FreeRADIUS x2]
        WG[WireGuard hub]
        DB[(PostgreSQL)]
        RQ[(Redis)]
    end
    subgraph External
        DAR[Safaricom Daraja]
        K2[Kopokopo]
        KRA[KRA eTIMS]
        SMS[SMS gateway]
        WA[WhatsApp Business API]
    end
    subgraph Site[Operator network]
        MT[MikroTik routers]
    end
    SUB --> CP
    SUB --> SPA
    OPS --> SPA
    US --> API
    SPA --> API
    CP --> API
    API --> DB
    API --> RQ
    WRK --> DB
    WRK --> RQ
    WRK <--> DAR
    WRK <--> K2
    WRK --> KRA
    WRK --> SMS
    WRK --> WA
    DAR --> API
    K2 --> API
    MT <-->|RADIUS auth + accounting| RAD
    RAD --> DB
    MT <-->|WireGuard| WG
    WRK -->|RouterOS API, CoA| WG
```

## 4. Modules (Django apps)

| App | Owns | Phase |
| --- | --- | --- |
| `core` | Base models, tenant context middleware, RLS helpers, encryption utils | 0 |
| `tenants` | Operator accounts, plans, our own platform billing, feature flags | 0 |
| `accounts` | Staff users, roles and permissions, 2FA, API tokens | 0 |
| `audit` | Append-only audit log of every change and money event | 0 |
| `customers` | Subscribers, contacts, addresses, consent records, KYC fields | 1 |
| `catalog` | Hotspot packages, PPPoE/static plans, speed profiles, vouchers, promo codes | 1 |
| `network` | Routers (NAS), sites, IP pools, WireGuard peers, onboarding scripts, router commands | 1 |
| `radius` | FreeRADIUS tables (`radcheck`, `radreply`, `radacct`, `nas`), sync from subscriptions, CoA/disconnect | 1 |
| `hotspot` | Captive portal views, access grants, device bindings, MAC handling | 1 |
| `payments` | Payment channels, raw events, M-Pesa/Kopokopo clients, matching, recovery, unmatched queue, wallet | 1 |
| `billing` | Subscriptions, invoices, credit notes, dunning, suspension rules | 2 |
| `notifications` | SMS, WhatsApp, email templates and delivery log | 1 |
| `compliance` | eTIMS submission, CA return exports, data subject requests, retention jobs | 2 |
| `reports` | Dashboard metrics, revenue, ARPU, churn, exports | 1 |
| `support` | Tickets, outage broadcasts | 2 |

### Layers

Apps are arranged in layers. An app may call apps in lower layers, never higher ones (decision D-012).

```text
Layer 4  Insight      reports   compliance   support
Layer 3  Money        billing ──► payments
Layer 2  Product      hotspot ──► catalog    customers
Layer 1  Network      radius ──► network
Layer 0  Foundation   core   tenants   accounts   audit   notifications
```

### How apps talk to each other (D-013)

1. **Service functions, downward.** Each app exposes `services.py` (and `selectors.py` for reads). Example: `billing` calls `radius.services.sync_subscription(sub)`. No app writes another app's models.
2. **Events, upward or sideways.** An app announces what happened with a signal from its `events.py`, sent after the transaction commits. Example: `payments` sends `payment_applied`; `billing` extends the subscription, `notifications` sends the receipt, `compliance` queues eTIMS, `audit` records it. `payments` never needs to know who listens.
3. **Celery tasks** for anything slow, external, scheduled or retried (M-Pesa, SMS, eTIMS, router commands, STK status queries).
4. **Shared tables for FreeRADIUS.** Only `radius` writes `radcheck`/`radreply`/`nas`; FreeRADIUS reads them and writes `radacct`.

### Processes

| Process | Role |
| --- | --- |
| Web (Django + DRF) | API, captive portal, provider callbacks, serves the built dashboard |
| Celery workers | Background and external work |
| Celery Beat | Schedules: billing run, expiry, recovery queries, reconciliation |
| FreeRADIUS | Answers routers from the RADIUS tables |

## 5. Data model (core entities)

```mermaid
erDiagram
    TENANT ||--o{ STAFF_USER : has
    TENANT ||--o{ ROUTER : owns
    TENANT ||--o{ CUSTOMER : serves
    TENANT ||--o{ PLAN : sells
    TENANT ||--o{ PAYMENT_CHANNEL : collects_via
    ROUTER ||--o{ SESSION : reports
    CUSTOMER ||--o{ SUBSCRIPTION : holds
    PLAN ||--o{ SUBSCRIPTION : defines
    CUSTOMER ||--o{ DEVICE : uses
    CUSTOMER ||--o{ INVOICE : billed
    CUSTOMER ||--|| WALLET : has
    PAYMENT_CHANNEL ||--o{ PAYMENT_EVENT : receives
    PAYMENT_EVENT ||--o| PAYMENT : becomes
    PAYMENT ||--o{ ALLOCATION : applied_by
    ALLOCATION }o--|| INVOICE : settles
    ALLOCATION }o--o| SUBSCRIPTION : activates
    SUBSCRIPTION ||--o{ SESSION : opens
    INVOICE ||--o| ETIMS_RECORD : reported_as
    TENANT ||--o{ VOUCHER : issues
```

Key fields and rules:

- **Tenant**: `id`, `name`, `slug`, `kra_pin`, `licence_type` (MNSP, Tier 3, CNSP), `status`, `platform_plan`.
- **Customer**: `tenant`, `account_number` (unique per tenant, used as M-Pesa paybill account), `phone` (stored E.164, `2547XXXXXXXX`), `type` (hotspot, pppoe, static), consent timestamps.
- **Plan**: `kind` (hotspot_package, pppoe_monthly, static_monthly), `price_kes`, `duration` (minutes or billing period), `rate_limit` (MikroTik format, e.g. `10M/10M`), `data_cap_mb` (optional), `shared_devices`.
- **Subscription**: `customer`, `plan`, `status` (pending, active, grace, suspended, expired, cancelled), `starts_at`, `ends_at`, `radius_username`, `radius_password` (encrypted). The single source of truth for "may this user be online?".
- **PaymentEvent**: raw callback or query result, stored unchanged (`source`, `payload` JSON, `received_at`, `signature_ok`). Never edited.
- **Payment**: normalised, unique on (`channel`, `provider_ref` such as the M-Pesa receipt `QHX12ABC34`). States: `received → matched → applied`, or `unmatched → assigned → applied`, or `reversed`.
- **Allocation**: links a payment to what it paid for. A payment can be split (for example: half to an overdue invoice, half to the wallet).
- **Session**: from RADIUS accounting (`radacct`) plus our own summary: start, stop, bytes in/out, MAC, IP, router.
- **Device**: MAC addresses seen per customer, for MAC-login and random-MAC handling.
- **AuditLog**: actor, tenant, action, object, before/after, IP, time. Append only.

Money is stored as integer cents of KES (`amount_cents`), never floats.

## 6. Key flows

### 6.1 Hotspot purchase (the flow that must never fail)

```mermaid
sequenceDiagram
    participant Phone
    participant MT as MikroTik
    participant CP as Captive portal
    participant API as Payments service
    participant DAR as Daraja / Kopokopo
    participant RAD as FreeRADIUS
    Phone->>MT: Connects to WiFi
    MT->>RAD: MAC auth (login-by=mac)
    RAD-->>MT: Reject (no active grant)
    MT->>Phone: Redirect to portal (mac, ip, link-login-only)
    Phone->>CP: Picks package, enters phone number
    CP->>API: Create checkout (idempotency key)
    API->>DAR: STK push
    DAR-->>Phone: PIN prompt
    Phone->>DAR: Enters PIN
    DAR->>API: Callback (receipt, amount)
    API->>API: Store raw event, match checkout, create grant
    CP->>API: Poll status every 2 s (max 90 s)
    API-->>CP: Paid: username + password
    CP->>MT: Auto-submit login to link-login-only
    MT->>RAD: Access-Request
    RAD-->>MT: Accept + Session-Timeout + Mikrotik-Rate-Limit
    MT->>Phone: Online, redirect to original page
```

Failure handling:

- **Callback late or missing**: a Celery job runs STK Push Query at 20 s, 45 s, 90 s, 5 min, then hourly for 24 h. A confirmed payment found this way is applied exactly as if the callback had arrived.
- **Portal closed before payment confirmed**: the device MAC now has a grant, so the next connection is let in by MAC auth. The customer also gets an SMS with a login code.
- **Random MAC / new device**: portal offers "Already paid? Enter M-Pesa code or phone number". Ownership is proved by the phone number that paid plus a one-time SMS code. The grant is re-bound to the new MAC; the number of devices is limited by `shared_devices`.
- **Duplicate callbacks**: unique constraint on the receipt number; the second insert is ignored.
- **Amount mismatch**: payment goes to the unmatched queue with the customer's wallet credited, never silently dropped.

### 6.2 PPPoE monthly billing

1. Celery Beat runs daily at 00:15 EAT: for every subscription ending within N days, create an invoice and send a reminder (SMS/WhatsApp) with paybill and account number.
2. Payments by STK, paybill (C2B) or till are matched by account number, then by phone number, then go to the unmatched queue.
3. An applied payment extends `ends_at`, updates `radcheck`/`radreply`, and if the user was suspended, sends a CoA or disconnect so the router re-authenticates with full speed.
4. At `ends_at` the subscription moves to `grace` (configurable hours), then `suspended`: RADIUS replies with a restricted profile (redirect to a "please pay" page via an address list), or rejects, as the operator chooses.

### 6.3 Missed-payment recovery and reconciliation

- Every incoming payment event is stored before processing (step 1), processed in a Celery task (step 2), and the task is retried with backoff on failure.
- Nightly reconciliation compares our payments against the provider's statement (Daraja Transaction Status for flagged items, Kopokopo transaction list) and opens an alert for any difference.
- Operators see an **Unmatched payments** inbox and assign each one in a click; every assignment is audit-logged.

### 6.4 Router onboarding (zero touch)

1. Operator adds a router in the dashboard and picks services (hotspot, PPPoE).
2. We generate a WireGuard key pair and tunnel IP (`10.64.x.y/32`), a RADIUS secret, and a one-time onboarding URL.
3. Operator pastes one line into the MikroTik terminal: `/tool fetch url="https://.../onboard/<token>.rsc" dst-path=onboard.rsc; /import onboard.rsc`.
4. The script configures WireGuard, `/radius` (hotspot + ppp, `src-address` = tunnel IP), `/radius incoming accept=yes` for CoA, the hotspot profile (`use-radius=yes`, `login-by=mac,http-chap`), walled garden for the portal and payment domains, and uploads our portal redirect page.
5. The router calls home; we verify RouterOS version (7.x required) and mark it online.

### 6.5 Router commands

The repo's command queue survives as `network.RouterCommand`: `type`, `params`, `status` (queued, sent, done, failed), `attempts`, `last_error`. Workers execute commands over the tunnel with the RouterOS API (`librouteros`). Commands are used for: disconnecting users, reading live stats, backups and config changes. Logging users in does **not** depend on commands; RADIUS does that.

## 7. Integrations

| Integration | What we use | Requirements |
| --- | --- | --- |
| Safaricom Daraja | STK Push, STK Push Query, C2B Register URL (validation + confirmation), Transaction Status | Each operator brings its own shortcode and Daraja app keys, stored encrypted per tenant. Callbacks are not signed, so we use a secret token in the callback URL, check source IPs, and always confirm by query before activating large amounts. |
| Kopokopo | STK (incoming payment requests), buy-goods webhooks | Verify the `X-KopoKopo-Signature` HMAC on every webhook. Operator keys encrypted per tenant. |
| KRA eTIMS | Invoice and credit note submission for each operator | Needs KRA approval as a third-party integrator (OSCU). Store the control unit's response (invoice number, QR, signature) on the invoice. Phase 2. |
| SMS | Africa's Talking or similar; operator can bring their own sender ID | Delivery receipts stored; per-tenant SMS credit balance. |
| WhatsApp | WhatsApp Business Cloud API, pre-approved templates | Phase 2. |
| MikroTik | RADIUS (auth, accounting, CoA on 3799), RouterOS API over WireGuard | RouterOS 7.x only. |

## 8. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Payment to connection | 95% of paid hotspot sessions online within 30 s of the M-Pesa PIN; 99.5% within 2 min |
| Lost payments | Zero. Every confirmed provider payment is applied or visible in the unmatched queue within 10 min |
| Availability | API and RADIUS 99.9% monthly; RADIUS runs on two servers, routers configured with both |
| RADIUS latency | p99 under 200 ms for Access-Request within Kenya |
| Scale (end of 2028) | 300 tenants, 1,000 routers, 150,000 subscribers, 100 RADIUS requests/s at peak, 20 payments/s at peak |
| Data recovery | RPO 5 min (continuous WAL archiving), RTO 1 h; restore tested every quarter |
| Security | TLS everywhere; 2FA for staff; Argon2 passwords; per-tenant encryption of provider credentials; rate limits on portal and login endpoints; OWASP ASVS level 2 as the checklist |
| Privacy | Data stored in Kenya; consent captured at sign-up; data export and delete on request; session logs kept 12 months then deleted (configurable, subject to legal advice) |
| Audit | Every money event and admin change audit-logged and immutable |
| Localisation | English and Kiswahili for portal, SMS and customer portal; times in EAT; currency KES |
| Devices | Captive portal under 100 KB, works on a 3G feature-level Android browser |
| Observability | Structured logs, error tracking, metrics dashboard, alerts on payment backlog, RADIUS errors, router offline |

## 9. Security requirements

- Do not copy the old repo's git history or any secrets from it (its old Kopokopo keys are no longer in use).
- Staff authentication: session cookies (HttpOnly, Secure, SameSite=Lax) with CSRF; no tokens in browser storage (D-024).
- All provider callbacks are idempotent, verified (signature, token, IP), and confirmed by a provider query before activation above a configurable amount.
- Staff roles: Owner, Admin, Finance, Support, Technician, Read-only; permission checks in the API, not just the UI.
- Tenant isolation: `TenantMiddleware` sets `app.tenant_id` on the database connection; RLS policies on every tenant table; automated tests try cross-tenant access on every endpoint.
- RADIUS shared secrets unique per router; RADIUS only reachable over WireGuard.
- Dependency scanning and secret scanning in CI; no secrets in the repo (pre-commit hook).
- Pen test before public launch (Phase 2).

## 10. Infrastructure

Start small and grow by moving pieces onto their own servers.

| Stage | Setup | Rough capacity |
| --- | --- | --- |
| Pilot (Phase 1) | 2 VMs in a Kenyan data centre. VM1: Django, Celery, Redis, Caddy (TLS), WireGuard hub, FreeRADIUS. VM2: PostgreSQL with backups, FreeRADIUS secondary. Docker Compose. | 20 tenants, 100 routers |
| Launch (Phase 2) | Add a PostgreSQL streaming replica, split Celery onto its own VM, offsite encrypted backups in a second Kenyan location | 100 tenants |
| Growth (Phase 3) | Second app VM behind a load balancer, managed PostgreSQL if available locally, separate RADIUS pair | 300+ tenants |

Tooling: GitHub Actions (lint, type check, tests, build images), Sentry for errors, Prometheus + Grafana (or a hosted equivalent) for metrics, Uptime Kuma for the public status page.

## 11. Repository layout

```text
ISP-BILLING/
  backend/
    config/              # settings (base, dev, prod), urls, celery, asgi/wsgi
    apps/
      core/ tenants/ accounts/ audit/
      customers/ catalog/ network/ radius/ hotspot/
      payments/ billing/ notifications/ compliance/ reports/ support/
    templates/portal/    # captive portal (server-rendered)
    tests/
    pyproject.toml
  frontend/
    dashboard/           # React + Vite + TypeScript, operator app
    customer-portal/     # React, subscriber self-service
  compose.yaml                    # local development stack (repo root)
  infra/
    freeradius/          # sql module config, queries, dictionary.mikrotik
    wireguard/
    mikrotik/            # onboarding .rsc templates
  docs/
    README.md                     # reading order
    STATUS.md                     # current phase
    01-business-report.md
    02-technical-requirements-architecture.md
    03-delivery-plan.md           # all phases
    04-decision-log.md
    05-design-system.md
    06-engineering-standards.md
    phase-reports/
  CLAUDE.md                       # rules for agents
  AGENTS.md                       # points to CLAUDE.md
```

## 12. Testing

- **Unit tests** for matching, allocation, proration, plan expiry; pytest + factory_boy.
- **Payment simulator**: fake Daraja and Kopokopo servers that send callbacks late, twice, never, or with wrong amounts. Every scenario in section 6.3 is a test.
- **RADIUS integration test**: FreeRADIUS in Docker, `radclient` sends Access-Request and accounting packets against the test database.
- **Router lab**: a MikroTik CHR (Cloud Hosted Router) VM runs the onboarding script and a real hotspot login in CI nightly.
- **Tenant isolation tests** on every API endpoint.
- **Coverage target**: 95% on `payments`; 90% on `billing` and `radius`; 80% on other apps.

## 13. Build plan

Superseded by the phase-by-phase plan in [03-delivery-plan.md](03-delivery-plan.md), which covers the whole project.

## 14. Open questions

Tracked in [04-decision-log.md](04-decision-log.md#open-questions-need-the-owners-decision) (Q1–Q7).
