import { Navigate, NavLink, Outlet } from 'react-router'

import { useSession } from '@/api/queries'
import { PageHeader } from '@/features/shell/placeholder-page'
import { cn } from '@/lib/utils'

import { settingsTabs } from './settings-tabs'

/** The ISP's settings. Only the tabs this person's role allows are shown (the API checks too). */
export function SettingsLayout() {
  const permissions = useSession().data?.permissions ?? []
  const tabs = settingsTabs.filter((t) => permissions.includes(t.capability))

  return (
    <>
      <PageHeader title="Settings" />
      <nav aria-label="Settings" className="mb-6 flex gap-1 border-b border-border">
        {tabs.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            className={({ isActive }) =>
              cn(
                '-mb-px border-b-2 px-3 py-2 text-sm font-medium',
                isActive
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted-foreground hover:text-foreground',
              )
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </>
  )
}

/** /settings opens the first tab this person can see. */
export function SettingsIndex() {
  const permissions = useSession().data?.permissions ?? []
  const first = settingsTabs.find((t) => permissions.includes(t.capability))
  return <Navigate to={first?.to ?? '/'} replace />
}

/** A tab opened directly by someone whose role doesn't include it. */
export function RequireCapability({ capability }: { capability: string }) {
  const permissions = useSession().data?.permissions ?? []
  return permissions.includes(capability) ? <Outlet /> : <Navigate to="/settings" replace />
}
