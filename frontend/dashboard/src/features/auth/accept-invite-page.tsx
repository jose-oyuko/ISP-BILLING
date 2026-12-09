import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useSearchParams } from 'react-router'
import { z } from 'zod'

import type { InvitationInfo } from '@/api/client'
import { useAcceptInvitation, useInvitation } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { roleLabel } from '@/features/settings/roles'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'

const newAccountSchema = z
  .object({
    full_name: z.string().trim().min(1, 'Enter your name.').max(150),
    password: z.string().min(10, 'Use at least 10 characters.'),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, {
    message: "The passwords don't match.",
    path: ['confirm'],
  })

const existingAccountSchema = z.object({
  full_name: z.string(),
  password: z.string().min(1, 'Enter your password.'),
  confirm: z.string(),
})

/** Where the emailed invitation link lands (D-068). */
export function AcceptInvitePage() {
  useTitle('Join your team')
  const [params, setParams] = useSearchParams()
  // Read once, then dropped from the address bar so the secret doesn't sit in the browser's
  // history or get shown on screen.
  const [token] = useState(() => params.get('token') ?? '')
  useEffect(() => {
    if (params.has('token')) setParams({}, { replace: true })
  }, [params, setParams])
  const invitation = useInvitation(token)
  const accept = useAcceptInvitation()

  if (accept.isSuccess && invitation.data) {
    return (
      <AuthLayout title="You're in">
        <div className="space-y-4">
          <Alert tone="success">
            You&apos;ve joined {invitation.data.tenant_name}. Log in to get started.
          </Alert>
          <Button asChild className="w-full">
            <Link to="/login">Log in</Link>
          </Button>
        </div>
      </AuthLayout>
    )
  }

  if (!token || invitation.isError || accept.error?.code === 'invitation_not_valid') {
    const message =
      invitation.error && invitation.error.code !== 'invitation_not_valid'
        ? invitation.error.message
        : 'This invitation has expired, was cancelled or was already used. Ask whoever invited you to send a new one.'
    return (
      <AuthLayout title="Join your team">
        <Alert>{message}</Alert>
      </AuthLayout>
    )
  }

  if (!invitation.data) {
    return (
      <AuthLayout title="Join your team">
        <div aria-busy="true" aria-label="Loading" className="space-y-3">
          <Skeleton className="h-5 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      </AuthLayout>
    )
  }

  return <AcceptForm token={token} info={invitation.data} accept={accept} />
}

function AcceptForm({
  token,
  info,
  accept,
}: {
  token: string
  info: InvitationInfo
  accept: ReturnType<typeof useAcceptInvitation>
}) {
  const existing = info.account_exists
  const form = useForm({
    resolver: zodResolver(existing ? existingAccountSchema : newAccountSchema),
    defaultValues: { full_name: '', password: '', confirm: '' },
  })
  const { errors } = form.formState

  // The server's password rules (e.g. "too common") come back as field errors.
  useEffect(() => {
    const serverError = accept.error?.fields.password?.[0]
    if (serverError) form.setError('password', { message: serverError })
  }, [accept.error, form])

  return (
    <AuthLayout title={`Join ${info.tenant_name}`}>
      <form
        onSubmit={form.handleSubmit(({ full_name, password }) =>
          accept.mutate({ token, password, full_name: existing ? '' : full_name }),
        )}
        noValidate
        className="space-y-4"
      >
        <p className="text-sm text-muted-foreground">
          You&apos;ve been invited to join <strong>{info.tenant_name}</strong> as{' '}
          <strong>{roleLabel(info.role)}</strong>, with the email {info.email}.
        </p>
        {existing && (
          <p className="text-sm text-muted-foreground">
            You already have an account. Enter its password to accept.
          </p>
        )}
        {accept.error && !accept.error.fields.password && <Alert>{accept.error.message}</Alert>}
        {!existing && (
          <Field label="Your name" error={errors.full_name?.message}>
            {(p) => <Input autoComplete="name" autoFocus {...p} {...form.register('full_name')} />}
          </Field>
        )}
        <Field label={existing ? 'Password' : 'Choose a password'} error={errors.password?.message}>
          {(p) => (
            <Input
              type="password"
              autoComplete={existing ? 'current-password' : 'new-password'}
              autoFocus={existing}
              {...p}
              {...form.register('password')}
            />
          )}
        </Field>
        {!existing && (
          <Field label="Repeat the password" error={errors.confirm?.message}>
            {(p) => (
              <Input
                type="password"
                autoComplete="new-password"
                {...p}
                {...form.register('confirm')}
              />
            )}
          </Field>
        )}
        <Button type="submit" className="w-full" disabled={accept.isPending}>
          {accept.isPending ? 'Joining…' : 'Accept invitation'}
        </Button>
      </form>
    </AuthLayout>
  )
}
