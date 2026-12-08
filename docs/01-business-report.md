# ISP Billing for Kenya: Feature Benchmark & Go-to-Market Roadmap

As of 7 December 2026 · Live version: https://claude.ai/artifact/UMaZ7oGqHx2pqYeRppKCGr

## Executive summary

We can win in Kenya by being the ISP billing system that never loses a payment. Prices are already set by the leaders, and features are close to equal. Reliability and compliance are not yet won.

- **The market is real and growing.** Kenya had 2.66 million fixed internet subscriptions by Q3 FY2025/26 (Jan–Mar 2026). Thousands of small ISPs, WISPs and hotspot operators serve the long tail beyond the big four, which hold about 77% of subscriptions.
- **The leaders are strong.** ISPman claims 7,700+ ISP clients and Centipid claims 7,000+. Both charge about 3% of hotspot revenue plus about KES 15–32 per active PPPoE user per month. Both cover hotspot, PPPoE, RADIUS, M-Pesa, vouchers and SMS.
- **The gaps are trust and compliance.** "I paid but I'm not connected" is the most common complaint operators and their customers raise. Neither leader puts KRA eTIMS invoicing, CA quarterly returns or Data Protection Act tooling at the front of its offer.
- **Our position:** "Never lose a shilling, never fail an audit." That means guaranteed payment-to-connection, automatic recovery of missed M-Pesa callbacks, eTIMS-ready invoices and regulator reports, sold with hands-on migration and local support.
- **Pricing:** match the market rather than undercut it. Charge 3% of hotspot revenue and KES 15 per active PPPoE user, with a free tier for the smallest operators. Compete on outcomes, not on price.
- **Target:** 50 paying ISPs by the end of the public launch (July 2027) and 300 by the end of 2028. At an average KES 4,000 per ISP, 300 ISPs is about KES 1.2 million monthly recurring revenue.

The existing `jose-oyuko/mikrotik` repo gives a working start for the hotspot captive portal, Kopokopo STK push, vouchers and router command queue. It must be rebuilt as a multi-tenant platform; no code or secrets are copied from it unreviewed.

## Kenya market context

Fixed internet in Kenya is growing fast and is concentrated at the top. That leaves a large, fragmented tail of small operators who need billing software.

| Indicator | Value | Source |
| --- | --- | --- |
| Fixed internet subscriptions | 2.66 million (Q3 FY2025/26, Jan–Mar 2026) | [CA via TechTrends](https://techtrendske.co.ke/2026/06/18/fixed-internet-subscriptions-rise-kenyan-homes/) |
| Growth | 7.4% in one quarter to 2.46 million (Oct–Dec 2025) | [Khusoko](https://khusoko.com/2026/04/08/kenya-ict-sector-statistics-q2-2025-2026/) |
| Fibre (FTTH) connections | About 1.38 million (Dec 2025) | [Khusoko](https://khusoko.com/2026/04/08/kenya-ict-sector-statistics-q2-2025-2026/) |
| Fixed wireless connections | About 721,000 (mid-2025) | [Techweez](https://techweez.com/2025/09/25/kenya-crosses-2-million-fiber-and-wireless-internet-connections/) |
| Top 4 share (Safaricom, Jamii, Wananchi, Poa) | 76.8% (Dec 2025) | [Khusoko](https://khusoko.com/2026/04/08/kenya-ict-sector-statistics-q2-2025-2026/) |
| Unlicensed ISPs found by CA | 132 across 15 counties | [Eastleigh Voice](https://eastleighvoice.co.ke/communications%20authority%20of%20kenya/139180/crackdown-on-illegal-isps-ca-uncovers-132-unlicensed-internet-providers-across-kenya) |

**Who buys ISP billing software.** Our customers are the operators outside the top four:

- **Hotspot operators** in estates, markets, hostels and campuses. They sell 1-hour to 30-day packages, often at KES 10–900, paid by M-Pesa.
- **WISPs and small fibre ISPs** with 20–5,000 PPPoE or static subscribers on monthly plans of about KES 1,500–5,000.
- **Landlords and estate networks** bundling internet with rent.
- **Institutions** (campuses, hotels, churches) running guest and student WiFi.

**Licensing shapes the buyer.** Small operators typically hold a Micro Network and Service Provider (MNSP) licence for one county: about KES 27,000 upfront and at least KES 25,000 a year. A Tier 3 licence covers up to three counties: KES 200,000 initial fee and 0.4% of gross turnover a year. Both licences carry reporting duties, so operators need clean subscriber and revenue records ([CA application form](https://www.ca.go.ke/sites/default/files/CA/Telecoms%20Forms/Application-Form-For-Electronic-Communications-Services1-TL-3.7.pdf)). The CA's crackdown on 132 unlicensed operators pushes more of the market towards formal records.

**What operators complain about.** Vendor blogs, support pages and regulator data repeat the same pains:

1. **"Paid but not connected."** A delayed Safaricom callback, a captive portal the phone never reached, or a phone's random MAC address leaves a paying customer offline ([Jasiyo](https://jasiyo.com/blog/isp-billing-system-mikrotik-hotspot-kenya), [Vunaflow](https://vunaflow.co.ke/blog/mikrotik-hotspot-mpesa-setup)).
2. **Manual reconciliation.** Staff match M-Pesa codes to customers by hand and log into MikroTik to reconnect lines ([Centipid](https://centipidbilling.com/blog/how-to-integrate-mpesa-with-a-billing-system)).
3. **Billing disputes.** Data billing drew 31.4% of data-related complaints to the CA in one quarter ([Nation](https://nation.africa/kenya/business/where-did-my-bundles-go-data-tops-telco-complaints-5664676)).
4. **Tax and privacy exposure.** eTIMS now applies to every business, and income tax returns are checked against eTIMS data from 1 January 2026 ([KPMG](https://assets.kpmg.com/content/dam/kpmgsites/ke/pdf/thought_leaderships/tax/2026/eTIMS.pdf.coredownload.inline.pdf)). The ODPC has fined telecoms for privacy breaches, including KES 700,000 against Liquid Telecom ([AllAfrica](https://allafrica.com/stories/202511100110.html)).

Open question: no public source gives a count of licensed small ISPs. The CA licensing register should be checked before we size the market precisely.

## Competitor benchmark

ISPman and Centipid are both Nairobi-based, feature-rich and priced almost the same. We cannot beat them on feature count at launch, so we must beat them on outcomes.

| | [ISPman](https://ispman.tech/) | [Centipid Billing](https://centipidbilling.com/) |
| --- | --- | --- |
| Claimed scale | 7,700+ ISPs, 4.7M+ subscribers | 7,000+ ISPs in 49 countries |
| Hotspot pricing | 3% of hotspot revenue | 3% of hotspot revenue |
| PPPoE / static pricing | KES 15 per active account per month | $0.25 (about KES 32) per active user; $0.20 above 500, $0.15 above 1,000 |
| Minimum per month | KES 515 base charge | $5 (KES 500) |
| Free entry | Free tier: up to 5 PPPoE and under KES 5,000 hotspot revenue | 14-day trial, no card |
| Payments | M-Pesa STK, card, vouchers; Kopokopo, Paystack, Flutterwave, Pawapay, ClickPesa | M-Pesa STK, paybill, till; Airtel Money, MTN MoMo, card, PayPal, Stripe |
| Network | MikroTik, Ruijie, OLT via SNMP; RADIUS; WireGuard VPN; edge stations | MikroTik, TP-Link Omada; RADIUS; SNMP alerts; remote Winbox; TR-069; SmartOLT ($15 per OLT) |
| Operations | Promo codes, hotspot roaming, MAC binding, reports | CRM pipeline, tickets, inventory, fibre map, expenses, multi-branch, agent voucher sales |
| Messaging | SMS (billed or own gateway), 1,000 free emails | SMS and WhatsApp |
| Apps and AI | Android app (iOS coming) | AI assistant, MCP integrations |
| Large ISPs | Pinnacle: white label, SLA, negotiated rates | Enterprise: 99.95% SLA, migration, annual contracts |

**What they do well.** Both turn M-Pesa payments into connected users automatically. Both price by usage, so a new operator pays almost nothing at the start. Centipid has the wider operations toolkit (CRM, fibre map, inventory). ISPman has edge infrastructure that keeps RADIUS close to the router.

**Where they are exposed.**

- **Compliance is not a headline feature.** Neither site leads with KRA eTIMS invoices, CA statutory returns or Data Protection Act tools.
- **Marketing claims are unverified and inconsistent.** Centipid claims 49 countries but lists 38. ISPman's free plan conflicts with its "base charge across all services" footnote. Operators notice this.
- **Payment recovery is vague.** Neither site explains how payments whose callback never arrived are found and applied.
- **Hotspot fees grow with success.** At 3% of revenue, an operator taking KES 500,000 a month pays KES 15,000 for hotspot alone. Larger hotspot operators will want a cap or a flat rate.

**Other players.** [XenFi](https://xenfi.net/wifi-billing-system-kenya), NasRadius (30-day trial, MikroTik v7), [Alternet](https://alternetispbilling.com/), [WiFiPay](https://wifipay.co.ke/), [Pawa](https://pawa.co.ke/blog/wifi-hotspot-system/), [Kamwifi](https://kamwifi.co.ke/saas/mikrotik-hotspot-billing) and [Jasiyo](https://jasiyo.com/blog/isp-billing-system-mikrotik-hotspot-kenya) compete mostly on hotspot billing. Splynx is the global reference for full ISP operations at $0.55 per subscriber below 1,000, so it is too expensive for most Kenyan operators ([Splynx](https://splynx.com/pricing/)).

## Feature requirements

Thirty features make a complete Kenyan ISP platform. Eighteen match what the leaders already offer, so operators can switch without losing anything. Nine put us ahead, mostly on payment reliability and compliance. Three are gaps we close later.

| Module | Feature | What it must do | Phase | vs leaders |
| --- | --- | --- | --- | --- |
| Payments | M-Pesa STK push | Daraja direct and Kopokopo; the customer enters only a phone number | Phase 1 · MVP | Parity |
| Payments | Paybill and till (C2B) | Match by account number or phone; apply to the right subscriber automatically | Phase 1 · MVP | Parity |
| Payments | Missed-callback recovery | Query M-Pesa for payments whose callback never came; the customer can claim with an M-Pesa code | Phase 1 · MVP | Ahead |
| Payments | Unmatched-payment queue | Hold payments with no match; staff assign them in one click | Phase 1 · MVP | Parity |
| Payments | Wallet and credit | Prepaid balance, partial payments, credit notes, refunds | Phase 2 · Launch | Parity |
| Payments | More channels | Airtel Money, cards via Paystack, bank transfer | Phase 3 · Growth | Parity |
| Network | Hotspot captive portal | Branded portal, packages, vouchers, promo codes, time and data limits | Phase 1 · MVP | Parity |
| Network | PPPoE and static billing | FreeRADIUS auth and accounting, speed profiles, auto suspend and reconnect | Phase 1 · MVP | Parity |
| Network | Zero-touch MikroTik onboarding | One pasted script sets up RADIUS, hotspot and a WireGuard tunnel | Phase 1 · MVP | Parity |
| Network | Offline-tolerant router link | Commands queue and retry; paid users stay online if the cloud is unreachable | Phase 1 · MVP | Ahead |
| Network | Random-MAC handling | Log in again by phone number or code; move a paid session to a new device | Phase 1 · MVP | Ahead |
| Network | Router monitoring | Uptime, CPU, bandwidth, alerts by SMS and WhatsApp, config backups | Phase 2 · Launch | Parity |
| Network | Fibre tools | OLT integration, ONU signal, TR-069 for customer routers, fibre map | Phase 3 · Growth | Catch-up |
| Network | More router brands | TP-Link Omada, Ruijie, UniFi | Phase 4 · Expand | Catch-up |
| Billing | Recurring invoicing | Billing dates, pro-rata, dunning, auto suspend on overdue | Phase 2 · Launch | Parity |
| Compliance | KRA eTIMS invoices | Every invoice and receipt submitted to eTIMS automatically | Phase 2 · Launch | Ahead |
| Compliance | CA statutory returns | One-click export of subscribers by technology and revenue for CA returns | Phase 2 · Launch | Ahead |
| Compliance | Data protection toolkit | Consent capture, retention rules, data export and delete, Kenyan hosting | Phase 2 · Launch | Ahead |
| Customers | Self-service portal | Pay, view balance and usage, change plan, raise tickets; installable web app | Phase 2 · Launch | Parity |
| Customers | SMS notifications | Receipts, expiry reminders, login details; own or bundled SMS gateway | Phase 1 · MVP | Parity |
| Customers | Swahili and USSD | Portal in Kiswahili; USSD menu to pay and check balance on feature phones | Phase 3 · Growth | Ahead |
| Customers | Support and WhatsApp | Tickets, outage broadcasts, WhatsApp notifications | Phase 2 · Launch | Parity |
| Operations | Dashboard | Revenue, collections, active users, ARPU, churn | Phase 1 · MVP | Parity |
| Operations | Staff roles and audit log | Permissions per role, every change logged, multi-branch | Phase 2 · Launch | Parity |
| Operations | Field technician app | Installations, photos, GPS, equipment issued | Phase 3 · Growth | Parity |
| Operations | Agent voucher sales | Voucher stock to agents, commission tracking | Phase 3 · Growth | Parity |
| Operations | Migration importer | Import subscribers from MikroTik, ISPman and Centipid exports in one session | Phase 2 · Launch | Ahead |
| Operations | API and webhooks | Public REST API for integrators and larger ISPs | Phase 3 · Growth | Parity |
| Trust | Public reliability page | Live uptime and median time from payment to connection, published | Phase 2 · Launch | Ahead |
| Expansion | Regional mobile money | MTN MoMo and Airtel Money in Uganda and Tanzania; multi-currency | Phase 4 · Expand | Catch-up |

The success measure for the payment features is one number: share of paid sessions connected within 30 seconds. We should publish it, target 99.5%, and treat every miss as a defect.

## Technical architecture

We rebuild the repo as one multi-tenant cloud platform. We keep its two best ideas: the M-Pesa STK flow and the router command queue.

```mermaid
flowchart TB
    subgraph EXT[External]
        U[Subscribers and staff<br/>captive portal, self-service, dashboard, mobile app]
        M[M-Pesa<br/>Daraja STK, paybill, till; Kopokopo as backup]
        K[KRA, SMS, WhatsApp<br/>eTIMS API, SMS gateway, WhatsApp Business API]
    end
    subgraph CLOUD[Cloud platform - multi-tenant]
        W[Web app and API<br/>Django, one tenant per ISP]
        P[Payments engine<br/>callbacks, matching, wallet, recovers missed payments]
        C[Compliance and messaging<br/>eTIMS invoices, CA returns, alerts]
        D[(PostgreSQL and Redis<br/>tenant data, audit log)]
        H[Router agent hub<br/>command queue with retries]
        R[FreeRADIUS<br/>PPPoE and hotspot auth, accounting]
    end
    subgraph SITE[Each operator site]
        MT[MikroTik router<br/>hotspot + PPPoE, WireGuard tunnel,<br/>keeps paid users online if cloud is down]
        AP[Access points, OLT, CPEs]
    end
    U <--> W
    M <-->|STK push, callbacks| P
    K <-->|invoices, SMS| C
    W --> D
    P -->|connect paid user| H
    H <-->|commands over WireGuard| MT
    R <-->|RADIUS| MT
    MT --- AP
```

The payments engine is the core of the product. It confirms every M-Pesa payment, recovers missed callbacks, and tells the router agent hub to connect the user.

| From the repo | Decision | Why |
| --- | --- | --- |
| Django, DRF, captive portal, vouchers, command queue | Keep | Working, tested in the field, familiar to the team |
| SQLite, one operator per install | Replace with PostgreSQL and a tenant per operator | Thousands of operators on one platform |
| Hardcoded Kopokopo keys | Never copied; secrets kept out of code (old keys no longer in use) | Keys are public in the repo history |
| Unverified `/api/payed/` callback | Add signature checks and an M-Pesa query before connecting | Stops fake "paid" callbacks |
| SSE loop holding a worker per payment | Celery workers and Redis | Scales to thousands of payments a minute |
| No PPPoE, no tests | Add FreeRADIUS, WireGuard, Celery billing jobs, eTIMS client, automated tests | Full ISP billing, safe releases |

Hosting should be in a Kenyan data centre, or abroad only with a documented cross-border transfer basis under the Data Protection Act.

## Pricing and business model

We match the market's usage-based pricing so switching costs nothing extra. We add a hotspot fee cap that makes us cheaper for the largest hotspot operators, the ones the leaders charge most.

| Plan | Price | Who it is for |
| --- | --- | --- |
| Starter | Free up to 10 active PPPoE or static users and KES 5,000 hotspot revenue a month | New operators testing the product |
| Growth | 3% of hotspot revenue, capped at KES 15,000 a month, plus KES 15 per active PPPoE or static user; minimum KES 500 | Most ISPs and hotspot operators |
| Business | Flat KES 25,000 a month up to 1,500 subscribers, then KES 12 per user; priority support and SLA | ISPs that want a fixed, budgetable bill |
| Enterprise | Custom; dedicated hosting, white label, annual contract | 10,000+ subscribers or multi-country |

eTIMS invoicing, CA returns and the data protection toolkit are included in every paid plan. Compliance is our wedge, so it must not be an upsell.

**What operators would pay on Growth:**

| Operator profile | Hotspot revenue (KES / month) | Active PPPoE users | Our fee (KES / month) | ISPman fee (KES / month) |
| --- | --- | --- | --- | --- |
| Starter | 10,000 | 5 | 500 (minimum) | 515 |
| Small ISP | 30,000 | 20 | 1,200 | 1,245* |
| Growing ISP | 150,000 | 100 | 6,000 | 6,150* |
| Established ISP | 500,000 | 350 | 20,250 | 20,700* |
| Hotspot-heavy | 1,000,000 | 50 | 15,750 | 30,750 |

\*ISPman figures from its published calculator, which includes some static accounts. The hotspot-heavy row is our own calculation at 3% plus KES 15 per user.

**Other revenue lines:**

- **Bundled SMS:** resell bulk SMS at a margin, or let operators bring their own gateway.
- **Onboarding and migration:** optional KES 5,000–15,000 for a done-for-you router setup and data import. Free for operators moving 100+ subscribers.
- **Hardware kits:** pre-configured MikroTik routers and access points sold through a distributor partner.
- **Licensing help:** a paid service to prepare MNSP and Tier 3 licence applications with a partner consultant.

**Money flow rule.** Customer payments go straight to the operator's own paybill or till. We never hold subscriber funds, because doing so would need a Central Bank of Kenya payment service licence. We collect only our own fee, monthly, by M-Pesa.

**Unit economics (assumptions to test in the pilot):** average revenue KES 4,000 per paying ISP a month; hosting, RADIUS and SMS cost KES 600–800 per ISP; gross margin about 80%. Customer acquisition through referrals and community groups should stay under KES 12,000 per ISP, or three months of revenue.

## Go-to-market strategy

We win first with hotspot-heavy operators and growing WISPs in one region, then spread through referrals. The message is: "Every paid customer connected, every invoice KRA-ready."

**Beachhead segments, in order:**

1. **Hotspot operators doing KES 300,000+ a month.** They pay the most under 3% pricing and feel "paid but not connected" most. Our fee cap and recovery features speak directly to them.
2. **WISPs with 50–1,000 PPPoE users** that have outgrown spreadsheets or a hotspot-only tool, and now face eTIMS checks.
3. **Licensed MNSP and Tier 3 operators** preparing CA returns and audits.
4. **New operators** who start on the free plan and grow with us.

**Channels:**

- **Community first.** Kenyan ISP owners gather in WhatsApp groups, Facebook groups and MikroTik training classes. Post useful content there: setup guides, eTIMS explainers, CA return templates.
- **Installer and reseller partners.** Network technicians set up most small ISPs. Pay them 20% of the first year's fees for each operator they bring, and give them a partner dashboard.
- **Equipment distributors.** Bundle a 3-month free plan with MikroTik and access point purchases at Nairobi distributors.
- **Referral credit.** One free month for both sides when an operator refers another.
- **Search and video.** Swahili and English YouTube and TikTok tutorials on MikroTik, M-Pesa and eTIMS. The leaders already run blogs; we need to outdo them on practical setup content.
- **Switching offer.** Free migration from ISPman, Centipid or a spreadsheet, plus a 60-day price match.

**Launch plan:**

1. **Pilot (Phase 1):** 5–10 operators in Nairobi and one secondary town, free, with weekly calls. Measure payment-to-connection time and support load.
2. **Case studies:** publish two pilot stories with real numbers, for example "recovered KES X in missed payments".
3. **Public launch (Phase 2):** open sign-up, partner programme, switching offer, public reliability page.
4. **Regional push (Phase 3):** field sales in Mombasa, Kisumu, Nakuru, Eldoret and Mt Kenya. The CA found most unlicensed operators in Coast and Mt Kenya, which signals underserved demand there.

**Support as a feature.** Answer on WhatsApp in Swahili and English within 15 minutes, 7am–10pm, every day. A small operator's revenue stops when hotspot login breaks, so speed of support wins loyalty.

## Roadmap

We reach paying customers in seven months and profit in about two years. Each phase ships product and a market goal together, and each gate must be met before the next phase starts.

| Phase | Dates | Build | Market | Gate to next phase |
| --- | --- | --- | --- | --- |
| 0 · Foundations | Dec 2026 – Jan 2027 | Multi-tenant core, PostgreSQL, secrets vault, CI and tests | Daraja production access, ODPC registration, recruit 10 pilot operators | Pilot operators signed, Daraja production live |
| 1 · MVP and pilot | Feb – Apr 2027 | Hotspot, PPPoE via FreeRADIUS, STK and paybill, payment recovery, vouchers, SMS | 5–10 operators free in Nairobi and one other town; weekly feedback calls | 99.5% of paid sessions connected within 30 seconds |
| **2 · Public launch** | **May – Jul 2027** | Invoicing, eTIMS, CA returns, customer portal, migration importer, WhatsApp, status page | Open sign-up, installer partners, switching offer, two pilot case studies | 50 paying ISPs, about KES 200,000 MRR |
| 3 · Growth | Aug 2027 – Jun 2028 | OLT and TR-069, field technician app, agent sales, USSD, Airtel Money, public API | Field sales in Mombasa, Kisumu, Nakuru, Eldoret and Mt Kenya; distributor bundles | 200 paying ISPs, about KES 800,000 MRR |
| 4 · Expand | Jul – Dec 2028 | MTN MoMo and Airtel Money for Uganda and Tanzania; Omada, Ruijie, UniFi; white label | 300 paying ISPs, about KES 1.2 million MRR; first enterprise deals | — |

Phase 2 is the turning point: compliance features ship and sign-up opens to the public. Revenue figures assume an average of KES 4,000 per paying ISP a month.

**Team and cost to break-even (assumptions):** two developers, one support and onboarding lead, and one part-time sales lead cost about KES 700,000–900,000 a month with hosting. At KES 4,000 per ISP and 80% gross margin, break-even needs about 220–280 paying ISPs. On this plan that arrives during Phase 3 or early Phase 4, around mid to late 2028.

## Risks, compliance and mitigations

The biggest risk is competing on features against two firms with 7,000+ customers each. Focus and reliability are the defence.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Leaders cut prices or copy our compliance features | Slower growth | Move fast on eTIMS and reliability; lock in with migration help, partners and support quality |
| Platform outage stops operators' revenue | Churn and reputation damage | Offline-tolerant router agent, multi-zone hosting, public status page, SLA credits |
| Payment errors or fraud (fake callbacks, code reuse) | Financial loss and lost trust | Verify webhook signatures, query M-Pesa to confirm, single-use codes, audit log |
| Leaked credentials, as happened in the current repo | Account takeover | Secrets in a vault, never in code; key rotation; security review before launch |
| Data Protection Act breach | ODPC fines, as with KES 700,000 against Liquid Telecom | Register with ODPC as a data processor, sign processor agreements, encrypt data, host in Kenya or with approved transfers |
| eTIMS or CA rules change | Rework | Keep integrations in separate modules; track KRA and CA notices; partner with a tax adviser |
| Holding customer funds by accident | Needs a CBK licence | Payments always go to the operator's own till or paybill |
| Safaricom Daraja outages or limits | Delayed connections | Kopokopo as second route; auto-recovery queue; grace access while confirmation is pending |
| Small team overstretched by support | Slow answers, churn | Self-help guides in Swahili and English, partner installers as first-line support |

**Compliance we need before launch:** register as a data processor with the ODPC; publish a privacy policy and processor agreement; register the company for eTIMS ourselves; and obtain Safaricom Daraja production access for the platform.

## Sources

Competitor facts come from the pages listed below, read in December 2026. Market figures come from news coverage of CA reports, not from the CA PDFs themselves. Vendor claims are unverified.

- [ISPman home](https://ispman.tech/), [pricing](https://ispman.tech/pricing) and [features](https://ispman.tech/features)
- [Centipid home](https://centipidbilling.com/), [pricing](https://centipidbilling.com/pricing) and [features](https://centipidbilling.com/features)
- [Khusoko: Kenya ICT sector statistics Q2 2025/26](https://khusoko.com/2026/04/08/kenya-ict-sector-statistics-q2-2025-2026/)
- [TechTrends: fixed internet subscriptions rise](https://techtrendske.co.ke/2026/06/18/fixed-internet-subscriptions-rise-kenyan-homes/)
- [Techweez: Kenya crosses 2 million fibre and wireless connections](https://techweez.com/2025/09/25/kenya-crosses-2-million-fiber-and-wireless-internet-connections/)
- [CA sector statistics, Q2 FY2025/26](https://www.ca.go.ke/sites/default/files/2026-04/Sector%20Statistics%20Report%20Q2%202025-2026.pdf)
- [Eastleigh Voice: CA finds 132 unlicensed ISPs](https://eastleighvoice.co.ke/communications%20authority%20of%20kenya/139180/crackdown-on-illegal-isps-ca-uncovers-132-unlicensed-internet-providers-across-kenya)
- [CA electronic communications licence application form](https://www.ca.go.ke/sites/default/files/CA/Telecoms%20Forms/Application-Form-For-Electronic-Communications-Services1-TL-3.7.pdf)
- [Nation: data tops telco complaints](https://nation.africa/kenya/business/where-did-my-bundles-go-data-tops-telco-complaints-5664676)
- [KPMG: eTIMS](https://assets.kpmg.com/content/dam/kpmgsites/ke/pdf/thought_leaderships/tax/2026/eTIMS.pdf.coredownload.inline.pdf)
- [AllAfrica: Liquid Telecom fined for data privacy breach](https://allafrica.com/stories/202511100110.html)
- [Jasiyo: MikroTik hotspot billing in Kenya](https://jasiyo.com/blog/isp-billing-system-mikrotik-hotspot-kenya)
- [Vunaflow: MikroTik hotspot with M-Pesa](https://vunaflow.co.ke/blog/mikrotik-hotspot-mpesa-setup)
- [Centipid: M-Pesa integration for ISPs](https://centipidbilling.com/blog/how-to-integrate-mpesa-with-a-billing-system)
- [XenFi](https://xenfi.net/wifi-billing-system-kenya), [Alternet](https://alternetispbilling.com/), [WiFiPay](https://wifipay.co.ke/), [Pawa](https://pawa.co.ke/blog/wifi-hotspot-system/), [Kamwifi](https://kamwifi.co.ke/saas/mikrotik-hotspot-billing)
- [Splynx pricing](https://splynx.com/pricing/)
- Repo reviewed: [jose-oyuko/mikrotik](https://github.com/jose-oyuko/mikrotik)
