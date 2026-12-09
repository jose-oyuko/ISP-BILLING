import { ArrowLeftRight, LogOut, ShieldCheck } from 'lucide-react'
import { useNavigate } from 'react-router'

import type { Session } from '@/api/client'
import { useLogout } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'

function initials(session: Session): string {
  const source = session.user.full_name || session.user.email
  const parts = source.split(/[\s@.]+/).filter(Boolean)
  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
}

export function UserMenu({ session }: { session: Session }) {
  const navigate = useNavigate()
  const logout = useLogout()

  return (
    <>
      {logout.isError && (
        <div className="fixed top-16 right-4 z-40 max-w-sm shadow-lg">
          <Alert>Could not log out: {logout.error.message} Try again.</Alert>
        </div>
      )}
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label="Your account"
          className="flex size-9 items-center justify-center rounded-full bg-primary-soft text-sm font-semibold text-primary"
        >
          {initials(session)}
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuLabel>
            <span className="block text-sm font-medium text-foreground">
              {session.user.full_name || session.user.email}
            </span>
            <span className="block">{session.user.email}</span>
            {session.role && (
              <span className="block capitalize">{session.role.replace('_', ' ')}</span>
            )}
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          {session.memberships.length > 1 && (
            <DropdownMenuItem onSelect={() => navigate('/select-isp')}>
              <ArrowLeftRight /> Switch ISP
            </DropdownMenuItem>
          )}
          <DropdownMenuItem onSelect={() => navigate('/security')}>
            <ShieldCheck /> Security
          </DropdownMenuItem>
          <DropdownMenuItem
            onSelect={() => logout.mutate(undefined, { onSuccess: () => navigate('/login') })}
          >
            <LogOut /> Log out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  )
}
