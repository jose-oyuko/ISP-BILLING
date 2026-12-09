import {
  Banknote,
  ChartColumn,
  FileText,
  House,
  type LucideIcon,
  MessageSquare,
  Network,
  Package,
  Palette,
  Settings,
  Users,
  Wifi,
} from 'lucide-react'

export type NavItem = {
  to: string
  label: string
  icon: LucideIcon
  /** What the page will do, and the delivery-plan phase that builds it. */
  comingIn?: { phase: string; summary: string }
}

export const ispNav: NavItem[] = [
  {
    to: '/',
    label: 'Home',
    icon: House,
    comingIn: {
      phase: '7.1',
      summary: "Today's money, active customers, unmatched payments and router health at a glance.",
    },
  },
  {
    to: '/customers',
    label: 'Customers',
    icon: Users,
    comingIn: {
      phase: '2.1',
      summary: 'Every subscriber with their phone, plan, balance and history.',
    },
  },
  {
    to: '/payments',
    label: 'Payments',
    icon: Banknote,
    comingIn: {
      phase: '3.1',
      summary: 'Every M-Pesa payment, matched to a customer, with an inbox for unmatched ones.',
    },
  },
  {
    to: '/hotspot',
    label: 'Hotspot',
    icon: Wifi,
    comingIn: {
      phase: '5.1',
      summary: 'Hotspot packages, vouchers and promo codes for your captive portal.',
    },
  },
  {
    to: '/plans',
    label: 'Plans',
    icon: Package,
    comingIn: {
      phase: '2.2',
      summary: 'The internet packages you sell: speed, time, data and price.',
    },
  },
  {
    to: '/billing',
    label: 'Billing',
    icon: FileText,
    comingIn: { phase: '6.1', summary: 'PPPoE and static subscriptions, invoices and reminders.' },
  },
  {
    to: '/network',
    label: 'Network',
    icon: Network,
    comingIn: { phase: '1.1', summary: 'Your sites, MikroTik routers and IP pools.' },
  },
  {
    to: '/messages',
    label: 'Messages',
    icon: MessageSquare,
    comingIn: { phase: '4.1', summary: 'SMS receipts, expiry reminders and outage notices.' },
  },
  {
    to: '/reports',
    label: 'Reports',
    icon: ChartColumn,
    comingIn: { phase: '7.2', summary: 'Revenue, collections and usage reports you can export.' },
  },
]

export const settingsNav: NavItem = {
  to: '/settings',
  label: 'Settings',
  icon: Settings,
  comingIn: { phase: '0.6', summary: 'Your team, two-factor login and the audit log.' },
}

export const platformNav: NavItem[] = [
  { to: '/platform/branding', label: 'Branding', icon: Palette },
]
