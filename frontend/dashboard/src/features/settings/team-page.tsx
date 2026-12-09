import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import type { ApiError, Role, Session, StaffMember } from '@/api/client'
import {
  useChangeMember,
  useInvitationAction,
  useInvitations,
  useInvite,
  useResetMemberTwoFactor,
  useSession,
  useStaff,
} from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th } from '@/components/ui/table'
import { formatDate, formatDateTime } from '@/lib/format'
import { useTitle } from '@/lib/use-title'

import { ROLES, assignableRoles, roleLabel } from './roles'

/** The ISP's team (D-068). Every change here is checked by the API and recorded in the audit
 * log; the page only hides what this person isn't allowed to do. */
export function TeamPage() {
  useTitle('Team')
  const session = useSession().data
  const canManage = session?.permissions.includes('staff.manage') ?? false

  return (
    <div className="space-y-8">
      {canManage && session && <InviteForm session={session} />}
      {session && <Members session={session} canManage={canManage} />}
      {canManage && session && <PendingInvitations session={session} />}
    </div>
  )
}

// --- Inviting -------------------------------------------------------------------------------

const inviteSchema = z.object({
  email: z.email('Enter a valid email address.'),
  role: z.enum(ROLES.map((r) => r.value) as [Role, ...Role[]]),
})

function InviteForm({ session }: { session: Session }) {
  const invite = useInvite()
  const roles = assignableRoles(session.role)
  const form = useForm({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: '', role: 'support' as Role },
  })
  const { errors } = form.formState
  const role = useWatch({ control: form.control, name: 'role' })

  return (
    <Card>
      <h2 className="mb-1 text-lg font-semibold">Invite someone</h2>
      <p className="mb-4 text-sm text-muted-foreground">
        They get an email with a link to join. The link works for 7 days.
      </p>
      <form
        onSubmit={form.handleSubmit((values) =>
          invite.mutate(values, { onSuccess: () => form.reset({ email: '', role: values.role }) }),
        )}
        noValidate
        className="space-y-4"
      >
        {invite.isSuccess && !form.formState.isDirty && (
          <Alert tone="success">Invitation sent to {invite.data.email}.</Alert>
        )}
        {invite.error && <Alert>{invite.error.message}</Alert>}
        <div className="grid gap-4 md:grid-cols-[1fr_14rem_auto] md:items-start">
          <Field label="Email" error={errors.email?.message}>
            {(p) => <Input type="email" autoComplete="off" {...p} {...form.register('email')} />}
          </Field>
          <Field label="Role" help={ROLES.find((r) => r.value === role)?.summary}>
            {(p) => (
              <Select {...p} {...form.register('role')}>
                {roles.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Button type="submit" className="md:mt-6" disabled={invite.isPending}>
            {invite.isPending ? 'Sending…' : 'Send invitation'}
          </Button>
        </div>
      </form>
    </Card>
  )
}

// --- Members --------------------------------------------------------------------------------

function Members({ session, canManage }: { session: Session; canManage: boolean }) {
  const staff = useStaff()
  const change = useChangeMember()
  const reset = useResetMemberTwoFactor()
  const [notice, setNotice] = useState<string | null>(null)
  const error: ApiError | null = change.error ?? reset.error

  /** Owners are managed only by owners, and nobody manages themselves (D-068). */
  const canEdit = (m: StaffMember) =>
    canManage && m.user_id !== session.user.id && (session.role === 'owner' || m.role !== 'owner')

  return (
    <section aria-labelledby="members-heading">
      <h2 id="members-heading" className="mb-3 text-lg font-semibold">
        Members
      </h2>
      {notice && !error && (
        <div className="mb-3">
          <Alert tone="success">{notice}</Alert>
        </div>
      )}
      {error && (
        <div className="mb-3">
          <Alert>{error.message}</Alert>
        </div>
      )}
      {staff.isError ? (
        <Alert>{staff.error.message}</Alert>
      ) : (
        <Table>
          <thead>
            <tr>
              <Th>Name</Th>
              <Th>Role</Th>
              <Th>Two-factor</Th>
              <Th>Last login</Th>
              <Th>Status</Th>
              {canManage && (
                <Th>
                  <span className="sr-only">Actions</span>
                </Th>
              )}
            </tr>
          </thead>
          <tbody>
            {staff.isPending && <LoadingRows columns={canManage ? 6 : 5} />}
            {staff.data?.results.map((m) => {
              const editable = canEdit(m)
              const name = m.full_name || m.email
              return (
                <tr key={m.id}>
                  <Td>
                    <div className="font-medium">
                      {name}
                      {m.user_id === session.user.id && (
                        <span className="text-muted-foreground"> (you)</span>
                      )}
                    </div>
                    {m.full_name && <div className="text-muted-foreground">{m.email}</div>}
                  </Td>
                  <Td>
                    {editable ? (
                      <Select
                        aria-label={`Role for ${name}`}
                        className="h-9 w-36 text-sm"
                        value={m.role}
                        disabled={change.isPending}
                        onChange={(e) => {
                          setNotice(null)
                          change.mutate(
                            { id: m.id, role: e.target.value as Role },
                            {
                              onSuccess: () =>
                                setNotice(`${name} is now ${roleLabel(e.target.value)}.`),
                            },
                          )
                        }}
                      >
                        {assignableRoles(session.role).map((r) => (
                          <option key={r.value} value={r.value}>
                            {r.label}
                          </option>
                        ))}
                      </Select>
                    ) : (
                      roleLabel(m.role)
                    )}
                  </Td>
                  <Td>
                    {m.two_factor_enabled ? (
                      <Badge tone="success">On</Badge>
                    ) : (
                      <Badge tone={['owner', 'admin'].includes(m.role) ? 'warning' : 'neutral'}>
                        Off
                      </Badge>
                    )}
                  </Td>
                  <Td className="whitespace-nowrap">{formatDateTime(m.last_login)}</Td>
                  <Td>
                    {m.is_active ? (
                      <Badge tone="success">Active</Badge>
                    ) : (
                      <Badge>Deactivated</Badge>
                    )}
                  </Td>
                  {canManage && (
                    <Td className="text-right whitespace-nowrap">
                      {editable && (
                        <div className="flex justify-end gap-2">
                          {m.two_factor_enabled && (
                            <ConfirmButton
                              label="Reset two-factor"
                              confirmLabel={`Reset for ${name}?`}
                              disabled={reset.isPending}
                              onConfirm={() => {
                                setNotice(null)
                                reset.mutate(m.id, {
                                  onSuccess: () =>
                                    setNotice(
                                      `${name} will set up two-factor login again at their next login.`,
                                    ),
                                })
                              }}
                            />
                          )}
                          {m.is_active ? (
                            <ConfirmButton
                              label="Deactivate"
                              confirmLabel={`Deactivate ${name}?`}
                              danger
                              disabled={change.isPending}
                              onConfirm={() => {
                                setNotice(null)
                                change.mutate(
                                  { id: m.id, is_active: false },
                                  {
                                    onSuccess: () =>
                                      setNotice(`${name} can no longer log in to this ISP.`),
                                  },
                                )
                              }}
                            />
                          ) : (
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={change.isPending}
                              onClick={() => {
                                setNotice(null)
                                change.mutate(
                                  { id: m.id, is_active: true },
                                  { onSuccess: () => setNotice(`${name} can log in again.`) },
                                )
                              }}
                            >
                              Reactivate
                            </Button>
                          )}
                        </div>
                      )}
                    </Td>
                  )}
                </tr>
              )
            })}
          </tbody>
        </Table>
      )}
    </section>
  )
}

// --- Pending invitations ----------------------------------------------------------------------

function PendingInvitations({ session }: { session: Session }) {
  const invitations = useInvitations()
  const action = useInvitationAction()
  const [notice, setNotice] = useState<string | null>(null)
  const rows = invitations.data?.results ?? []

  if (invitations.isSuccess && rows.length === 0) return null

  return (
    <section aria-labelledby="invitations-heading">
      <h2 id="invitations-heading" className="mb-3 text-lg font-semibold">
        Pending invitations
      </h2>
      {notice && !action.error && (
        <div className="mb-3">
          <Alert tone="success">{notice}</Alert>
        </div>
      )}
      {action.error && (
        <div className="mb-3">
          <Alert>{action.error.message}</Alert>
        </div>
      )}
      {invitations.isError ? (
        <Alert>{invitations.error.message}</Alert>
      ) : (
        <Table>
          <thead>
            <tr>
              <Th>Email</Th>
              <Th>Role</Th>
              <Th>Invited by</Th>
              <Th>Link works until</Th>
              <Th>
                <span className="sr-only">Actions</span>
              </Th>
            </tr>
          </thead>
          <tbody>
            {invitations.isPending && <LoadingRows columns={5} />}
            {rows.map((inv) => {
              const allowed = session.role === 'owner' || inv.role !== 'owner'
              return (
                <tr key={inv.id}>
                  <Td className="font-medium">{inv.email}</Td>
                  <Td>{roleLabel(inv.role)}</Td>
                  <Td>{inv.invited_by}</Td>
                  <Td className="whitespace-nowrap">{formatDate(inv.expires_at)}</Td>
                  <Td className="text-right whitespace-nowrap">
                    {allowed && (
                      <div className="flex justify-end gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={action.isPending}
                          onClick={() => {
                            setNotice(null)
                            action.mutate(
                              { id: inv.id, action: 'resend' },
                              {
                                onSuccess: () => setNotice(`A new link was sent to ${inv.email}.`),
                              },
                            )
                          }}
                        >
                          Resend
                        </Button>
                        <ConfirmButton
                          label="Cancel invitation"
                          confirmLabel={`Cancel for ${inv.email}?`}
                          danger
                          disabled={action.isPending}
                          onConfirm={() => {
                            setNotice(null)
                            action.mutate(
                              { id: inv.id, action: 'revoke' },
                              {
                                onSuccess: () =>
                                  setNotice(`The invitation for ${inv.email} was cancelled.`),
                              },
                            )
                          }}
                        />
                      </div>
                    )}
                  </Td>
                </tr>
              )
            })}
          </tbody>
        </Table>
      )}
    </section>
  )
}

// --- Small pieces -----------------------------------------------------------------------------

/** Two clicks for anything that locks someone out: the first asks, the second does it. */
function ConfirmButton({
  label,
  confirmLabel,
  onConfirm,
  danger = false,
  disabled = false,
}: {
  label: string
  confirmLabel: string
  onConfirm: () => void
  danger?: boolean
  disabled?: boolean
}) {
  const [asking, setAsking] = useState(false)
  if (!asking) {
    return (
      <Button size="sm" variant="secondary" disabled={disabled} onClick={() => setAsking(true)}>
        {label}
      </Button>
    )
  }
  return (
    <span className="inline-flex items-center gap-2">
      <span className="text-sm">{confirmLabel}</span>
      <Button
        size="sm"
        variant={danger ? 'danger' : 'primary'}
        disabled={disabled}
        onClick={() => {
          setAsking(false)
          onConfirm()
        }}
      >
        Yes
      </Button>
      <Button size="sm" variant="ghost" onClick={() => setAsking(false)}>
        No
      </Button>
    </span>
  )
}

function LoadingRows({ columns }: { columns: number }) {
  return (
    <>
      {Array.from({ length: 3 }, (_, row) => (
        <tr key={row} aria-hidden>
          {Array.from({ length: columns }, (_, col) => (
            <Td key={col}>
              <Skeleton className="h-5 w-full" />
            </Td>
          ))}
        </tr>
      ))}
    </>
  )
}
