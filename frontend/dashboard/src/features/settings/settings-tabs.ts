/** The ISP settings tabs, and the capability each needs (the API checks it too). */
export const settingsTabs = [
  { to: '/settings/team', label: 'Team', capability: 'staff.view' },
  { to: '/settings/audit', label: 'Audit log', capability: 'audit.view' },
] as const
