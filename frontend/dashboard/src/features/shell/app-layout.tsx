import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'

import { useSession } from '@/api/queries'
import { Logo } from '@/components/logo'
import { useProductName } from '@/lib/use-product-name'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

import { settingsTabs } from '@/features/settings/settings-tabs'

import { ispNav, platformNav, settingsNav, type NavItem } from './nav'
import { UserMenu } from './user-menu'

export function AppLayout() {
  const session = useSession().data
  const product = useProductName()
  const location = useLocation()
  // The mobile menu stays open only on the page where it was opened, so navigating closes it.
  const [menuOpenOn, setMenuOpenOn] = useState<string | null>(null)
  const menuOpen = menuOpenOn === location.pathname

  if (!session) return null
  const hasTenant = Boolean(session.tenant)
  const hasSettings = settingsTabs.some((t) => session.permissions.includes(t.capability))

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-background px-4">
        <Button
          variant="ghost"
          size="icon"
          className="md:hidden"
          aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpenOn(menuOpen ? null : location.pathname)}
        >
          {menuOpen ? <X /> : <Menu />}
        </Button>
        <div className="flex items-center gap-2 md:w-52">
          <Logo className="size-7" />
          <span className="hidden font-semibold sm:inline">{product}</span>
        </div>
        {session.tenant && (
          <span
            className="truncate border-l border-border pl-3 font-medium"
            data-testid="tenant-name"
          >
            {session.tenant.name}
          </span>
        )}
        <div className="ml-auto">
          <UserMenu session={session} />
        </div>
      </header>

      <div className="flex">
        {menuOpen && (
          // Dims the page behind the mobile menu; tapping it closes the menu.
          <div
            aria-hidden
            className="fixed inset-0 top-14 z-10 bg-foreground/30 md:hidden"
            onClick={() => setMenuOpenOn(null)}
          />
        )}
        <nav
          aria-label="Main"
          className={cn(
            'fixed inset-y-0 top-14 z-20 w-60 shrink-0 overflow-y-auto border-r border-border bg-muted p-3 md:sticky md:block md:h-[calc(100vh-3.5rem)]',
            menuOpen ? 'block' : 'hidden',
          )}
        >
          {hasTenant && (
            <>
              <NavList items={ispNav} />
              {hasSettings && (
                <>
                  <div className="my-3 h-px bg-border" />
                  <NavList items={[settingsNav]} />
                </>
              )}
            </>
          )}
          {session.user.is_platform_staff && (
            <>
              <p className="mt-4 mb-1 px-3 text-xs font-medium text-muted-foreground uppercase">
                Platform
              </p>
              <NavList items={platformNav} />
            </>
          )}
        </nav>

        <main className="min-w-0 flex-1 px-4 py-8 md:px-8">
          <div className="mx-auto max-w-[1280px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

function NavList({ items }: { items: NavItem[] }) {
  return (
    <ul className="space-y-0.5">
      {items.map(({ to, label, icon: Icon }) => (
        <li key={to}>
          <NavLink
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium',
                isActive
                  ? 'bg-primary-soft text-primary'
                  : 'text-muted-foreground hover:bg-background hover:text-foreground',
              )
            }
          >
            <Icon aria-hidden className="size-4" />
            {label}
          </NavLink>
        </li>
      ))}
    </ul>
  )
}
