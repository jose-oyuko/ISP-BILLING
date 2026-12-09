# Design System

Direction **A: Calm fintech** (decision D-050). The feeling we want: *trustworthy, clear, quiet*. An ISP owner should open the dashboard and know in five seconds whether money is flowing and the network is up.

Inspiration: Stripe Dashboard, Mercury. Not copied; used for spacing, hierarchy and calm.

## 1. Principles

1. **Numbers first.** Money and counts are the largest, clearest things on the page.
2. **One accent colour.** The brand colour is for primary actions and key highlights only. Everything else is neutral.
3. **Status is always explicit.** Colour plus a word (never colour alone): "Active", "Suspended", "Unmatched".
4. **Quiet until something is wrong.** Alerts are rare and meaningful: unmatched payments, router offline, failed eTIMS.
5. **Plain language.** "Payment received" not "Transaction processed successfully". Short labels, sentence case.
6. **Fast on modest hardware.** Operators may use older laptops and phones on mobile data.

## 2. Tokens

Stripe-inspired palette (decision D-065). All colours are defined once as Tailwind theme variables in `frontend/dashboard/src/index.css`; components never hard-code hex values. The product name is a platform setting (D-064), not part of the design.

| Token | Value | Use |
| --- | --- | --- |
| `primary` | Purple `#635BFF` (hover `#5147E5`, soft `#EEEDFF`) | Primary buttons, active nav, links, key chart series |
| `background` | White `#FFFFFF` | Page, cards |
| `muted` | `#F6F9FC` | Sidebar, side panels, table headers, login background |
| `border` | `#E3E8EE` | Lines and card borders |
| `foreground` | Navy `#0A2540` | Main text |
| `muted-foreground` | `#425466` | Secondary text, labels |
| `success` | `#15803D` (soft `#DCFCE7`) | Paid, active, online |
| `warning` | `#B45309` (soft `#FEF3C7`) | Grace, pending, needs attention |
| `danger` | `#C62828` (soft `#FDECEC`) | Suspended, failed, offline, destructive actions |
| `info` | `#1D4ED8` (soft `#DBEAFE`) | Neutral information |

All text/background pairs must meet WCAG 2.1 AA contrast (4.5:1 for body text).

### Typography

- **Font:** Inter (self-hosted, not from a CDN), fallback to system UI fonts.
- **Numbers:** tabular figures (`font-variant-numeric: tabular-nums`) everywhere money or counts appear, so columns line up.
- **Scale:** 12 (captions) · 14 (body, tables) · 16 (forms) · 20 (section titles) · 24 (page titles) · 32 (big stat numbers).
- **Weights:** 400 regular, 500 medium for labels and buttons, 600 semibold for titles and big numbers.

### Spacing, shape, depth

- 4 px base grid; common steps 8, 12, 16, 24, 32.
- Corner radius 8 px (cards, inputs, buttons); 6 px for small elements; pills for status badges.
- Cards: white, 1 px border, no heavy shadows (a very soft shadow on hover only).
- Content max width 1280 px; tables may go full width.

## 3. Layout (dashboard)

```
┌───────────────────────────────────────────────────────────────────────┐
│ [Logo] Kahawa Net ▾        🔍 Search customers, receipts…     ? 🔔 JO │  top bar
├──────────────┬────────────────────────────────────────────────────────┤
│ Home         │  Page title                              [Primary btn] │
│ Customers    │  Short description                                     │
│ Payments  •3 │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │
│ Hotspot      │  │ KES      │ │ Active   │ │ Unmatched│ │ Routers  │   │
│ Plans        │  │ 84,320   │ │ 1,204    │ │ 3        │ │ 12 / 12  │   │
│ Billing      │  └──────────┘ └──────────┘ └──────────┘ └──────────┘   │
│ Network      │  ┌───────────────────────────────┐ ┌────────────────┐  │
│ Messages     │  │ Revenue (30 days) chart       │ │ Needs attention│  │
│ Reports      │  └───────────────────────────────┘ └────────────────┘  │
│ ──────────── │  Recent payments table                                 │
│ Settings     │                                                        │
└──────────────┴────────────────────────────────────────────────────────┘
```

- **Sidebar navigation:** Home, Customers, Payments (badge = unmatched count), Hotspot (packages, vouchers, promo codes), Plans, Billing (invoices, subscriptions), Network (sites, routers, IP pools), Messages, Reports, Settings (team, payment channels, portal branding, tax, audit log). Items appear only when their phase is built.
- **Global search** finds customers (name, phone, account number) and payments (M-Pesa receipt).
- **Mobile:** sidebar collapses into a menu; tables become stacked cards; primary actions stay reachable.

## 4. Components (shadcn/ui based)

| Component | Rules |
| --- | --- |
| **Stat card** | Label (small, muted) · big number · change vs previous period (green/red with arrow and words) |
| **Data table** | Sticky header, sortable columns, filters above, pagination below, row click opens detail; empty state with a helpful next step |
| **Status badge** | Pill with dot + word; colour from the status map below |
| **Money** | Always `KES 1,250` (no decimals unless non-zero: `KES 1,250.50`); right-aligned in tables |
| **Phone** | Shown as `0712 345 678`; stored as `254712345678` |
| **Dates** | `8 Dec 2026, 14:05` in EAT; relative ("5 min ago") only in activity feeds, with the exact time on hover |
| **Forms** | Labels above inputs; help text below; errors in red under the field in plain words; primary button bottom-right |
| **Dialogs** | For short tasks only (assign payment, record cash). Destructive actions require typing or a clear second confirmation |
| **Toasts** | Brief success messages; errors that need action stay on the page, not in a toast |
| **Timeline** | Payment and subscription history: vertical list of events with time, actor, and detail |
| **Empty states** | Explain what goes here and offer the action ("No routers yet. Add your first router") |
| **Loading** | Skeletons matching the layout, not spinners for whole pages |

### Status colour map

| Status | Colour |
| --- | --- |
| Active, Paid, Applied, Online, Matched | Success (green) |
| Pending, Grace, Awaiting payment, Assigned | Warning (amber) |
| Suspended, Failed, Offline, Reversed, Unmatched | Danger (red) |
| Expired, Cancelled, Archived | Neutral (slate) |

## 5. Captive portal (server-rendered)

Decision D-051. Separate from the dashboard: no React, no Tailwind build needed at runtime, under 100 KB total.

```
┌─────────────────────────┐
│   [Tenant logo]         │
│   Kahawa Net Wi-Fi      │
│   EN | SW               │
├─────────────────────────┤
│ ┌─────────────────────┐ │
│ │ KES 20      1 hour  │ │  ← big tappable cards, tenant colour on selection
│ │ 2 Mbps              │ │
│ └─────────────────────┘ │
│ ┌─────────────────────┐ │
│ │ KES 50     24 hours │ │
│ └─────────────────────┘ │
│                         │
│ Phone: [07__ ___ ___]   │
│ [  Pay with M-Pesa  ]   │
│                         │
│ Already paid? Voucher?  │
│ Help: 0712 345 678      │
└─────────────────────────┘
```

- Tenant logo and brand colour; everything else white and slate.
- System font stack (no web font download).
- Buttons at least 48 px tall; inputs use the numeric keypad for phone numbers.
- Clear waiting screen: "Check your phone and enter your M-Pesa PIN", with a countdown and what to do if nothing arrives.
- Every message in English and Kiswahili.

## 6. Customer portal (Stage 2)

Same tokens and components as the dashboard, mobile-first, tenant-branded. Big "Pay now" action, current plan and expiry at the top.

## 7. Accessibility checklist

- WCAG 2.1 AA contrast; visible focus rings; full keyboard navigation.
- Status never shown by colour alone.
- Form fields have labels; errors are announced to screen readers.
- Touch targets at least 44 × 44 px.

## 8. Writing style in the interface

- Sentence case for everything ("Add router", not "Add Router").
- Verbs on buttons ("Assign payment", "Disconnect user").
- Numbers with thousands separators; currency always shown.
- No jargon on subscriber-facing screens: "Internet package", not "Hotspot profile".
