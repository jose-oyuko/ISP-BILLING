import type { AuditEntry } from '@/api/client'

import { roleLabel } from './roles'

/** What each recorded action means, in plain words. Unknown actions show their code. */
export const ACTIONS: Record<string, string> = {
  'auth.login': 'Logged in',
  'auth.login_failed': 'Failed login',
  'auth.login_refused': 'Login refused',
  'auth.logout': 'Logged out',
  'auth.tenant_selected': 'Opened this ISP',
  'auth.password_reset': 'Reset their password',
  'auth.two_factor_enabled': 'Turned on two-factor login',
  'auth.backup_codes_regenerated': 'Made new backup codes',
  'staff.added': 'Joined the team',
  'staff.changed': 'Team member changed',
  'staff.invitation_sent': 'Invited someone',
  'staff.invitation_resent': 'Resent an invitation',
  'staff.invitation_revoked': 'Cancelled an invitation',
  'staff.two_factor_reset': "Reset someone's two-factor login",
  'tenant.created': 'ISP created',
  'tenant.updated': 'ISP details changed',
}

type Json = Record<string, unknown> | null

/** A one-line summary of an entry's details and changes, for people, not developers. */
export function describe(entry: AuditEntry): string {
  const details = (entry.details as Json) ?? {}
  const before = (entry.before as Json) ?? {}
  const after = (entry.after as Json) ?? {}
  const parts: string[] = []

  if (typeof details.email === 'string') parts.push(details.email)
  if (typeof details.role === 'string') parts.push(`as ${roleLabel(details.role)}`)
  if (typeof details.reason === 'string') parts.push(details.reason.replaceAll('_', ' '))
  if (details.two_factor === 'backup_code') parts.push('with a backup code')

  if (entry.action === 'staff.added' || entry.action === 'staff.changed') {
    if (typeof after.email === 'string') parts.push(after.email)
    if (before.role !== after.role && typeof after.role === 'string') {
      parts.push(
        before.role
          ? `role ${roleLabel(String(before.role))} → ${roleLabel(after.role)}`
          : `as ${roleLabel(after.role)}`,
      )
    }
    if (before.is_active === true && after.is_active === false) parts.push('deactivated')
    if (before.is_active === false && after.is_active === true) parts.push('reactivated')
  } else if (entry.action === 'tenant.updated') {
    const changed = Object.keys(after).filter(
      (k) => JSON.stringify(before[k]) !== JSON.stringify(after[k]),
    )
    if (changed.length) parts.push(`changed ${changed.join(', ').replaceAll('_', ' ')}`)
  }
  if (entry.ip) parts.push(`from ${entry.ip}`)
  return parts.join(' · ')
}
