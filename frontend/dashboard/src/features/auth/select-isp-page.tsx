import { ChevronRight } from 'lucide-react'
import { Navigate, useNavigate } from 'react-router'

import { useSelectTenant, useSession } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'

export function SelectIspPage() {
  useTitle('Choose an ISP')
  const navigate = useNavigate()
  const session = useSession().data
  const select = useSelectTenant()

  if (!session) return <Navigate to="/login" replace />
  if (session.memberships.length === 0) return <Navigate to="/" replace /> // RequireTenant explains

  return (
    <AuthLayout title="Choose an ISP">
      <p className="mb-4 text-sm text-muted-foreground">You work for more than one ISP.</p>
      {select.error && <Alert>{select.error.message}</Alert>}
      <ul className="mt-2 divide-y divide-border rounded-md border border-border">
        {session.memberships.map((m) => (
          <li key={m.tenant_id}>
            <button
              type="button"
              disabled={select.isPending}
              onClick={() => select.mutate(m.tenant_id, { onSuccess: () => navigate('/') })}
              className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-muted"
            >
              <span>
                <span className="block font-medium">{m.tenant_name}</span>
                <span className="text-sm text-muted-foreground capitalize">
                  {m.role.replace('_', ' ')}
                </span>
              </span>
              <ChevronRight aria-hidden className="size-4 text-muted-foreground" />
            </button>
          </li>
        ))}
      </ul>
    </AuthLayout>
  )
}
