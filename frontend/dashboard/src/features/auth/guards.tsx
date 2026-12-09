import { Navigate, Outlet, useLocation, useNavigate } from 'react-router'

import { useLogout, useSession } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

/** Only logged-in people get past; others go to the login page and come back afterwards. */
export function RequireAuth() {
  const session = useSession()
  const location = useLocation()

  if (session.isPending) return <ShellSkeleton />
  if (session.isError) {
    return (
      <main className="mx-auto max-w-md p-8">
        <Alert>{session.error.message}</Alert>
        <Button variant="secondary" className="mt-4" onClick={() => session.refetch()}>
          Try again
        </Button>
      </main>
    )
  }
  const next = encodeURIComponent(location.pathname + location.search)
  if (!session.data) return <Navigate to={`/login?next=${next}`} replace />
  // Owners, admins and platform staff can't use anything until two-factor login is on (D-067).
  const { required, enabled } = session.data.two_factor
  if (required && !enabled && location.pathname !== SETUP_PATH) {
    return <Navigate to={`${SETUP_PATH}?next=${next}`} replace />
  }
  return <Outlet />
}

const SETUP_PATH = '/setup-two-factor'

/** ISP pages need a chosen ISP. Platform staff without one go to the platform pages. Anyone
 * else (e.g. removed from their ISP while logged in) is told so, never bounced around. */
export function RequireTenant() {
  const session = useSession().data
  if (session?.tenant) return <Outlet />
  if (session && session.memberships.length > 0) return <Navigate to="/select-isp" replace />
  if (session?.user.is_platform_staff) return <Navigate to="/platform/branding" replace />
  return <NoAccess />
}

function NoAccess() {
  const navigate = useNavigate()
  const logout = useLogout()
  return (
    <div className="mx-auto max-w-md py-12">
      <Alert>
        You no longer have access to any ISP. Ask the ISP&apos;s owner to add you again.
      </Alert>
      <Button
        variant="secondary"
        className="mt-4"
        onClick={() => logout.mutate(undefined, { onSuccess: () => navigate('/login') })}
      >
        Log out
      </Button>
    </div>
  )
}

export function RequirePlatformStaff() {
  const session = useSession().data
  return session?.user.is_platform_staff ? <Outlet /> : <Navigate to="/" replace />
}

function ShellSkeleton() {
  return (
    <div className="flex min-h-screen" aria-busy="true" aria-label="Loading">
      <div className="hidden w-60 border-r border-border p-4 md:block">
        <Skeleton className="mb-6 h-8 w-32" />
        {Array.from({ length: 8 }, (_, i) => (
          <Skeleton key={i} className="mb-3 h-6 w-full" />
        ))}
      </div>
      <div className="flex-1 p-8">
        <Skeleton className="mb-4 h-8 w-48" />
        <Skeleton className="h-32 w-full" />
      </div>
    </div>
  )
}
