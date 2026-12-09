import type { Role } from '@/api/client'

/** Roles in the order they're offered, with what each can do (D-024). */
export const ROLES: { value: Role; label: string; summary: string }[] = [
  { value: 'owner', label: 'Owner', summary: 'Everything, including managing other owners.' },
  { value: 'admin', label: 'Admin', summary: 'Everything except managing owners.' },
  { value: 'finance', label: 'Finance', summary: 'Payments, invoices and reports.' },
  { value: 'support', label: 'Support', summary: 'Customers and their problems.' },
  { value: 'technician', label: 'Technician', summary: 'Routers, sites and the network.' },
  { value: 'read_only', label: 'Read-only', summary: 'Can look, but not change anything.' },
]

export function roleLabel(role: string): string {
  return ROLES.find((r) => r.value === role)?.label ?? role
}

/** The roles this person may give: only owners make owners (D-068). */
export function assignableRoles(myRole: string | null | undefined) {
  return ROLES.filter((r) => myRole === 'owner' || r.value !== 'owner')
}
