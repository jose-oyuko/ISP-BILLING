import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useSearchParams } from 'react-router'
import { z } from 'zod'

import { useConfirmPasswordReset } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'

const schema = z
  .object({
    new_password: z.string().min(10, 'Use at least 10 characters.'),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, {
    message: "The passwords don't match.",
    path: ['confirm'],
  })

export function ResetPasswordPage() {
  useTitle('Choose a new password')
  const [params] = useSearchParams()
  const uid = params.get('uid') ?? ''
  const token = params.get('token') ?? ''
  const confirm = useConfirmPasswordReset()
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: { new_password: '', confirm: '' },
  })
  const { errors } = form.formState

  // The server's password rules (e.g. "too common") come back as field errors.
  useEffect(() => {
    const serverError = confirm.error?.fields.new_password?.[0]
    if (serverError) form.setError('new_password', { message: serverError })
  }, [confirm.error, form])

  if (confirm.isSuccess) {
    return (
      <AuthLayout title="Password changed">
        <div className="space-y-4">
          <Alert tone="success">Your new password is set. You can log in with it now.</Alert>
          <Button asChild className="w-full">
            <Link to="/login">Log in</Link>
          </Button>
        </div>
      </AuthLayout>
    )
  }

  const linkProblem =
    !uid || !token || confirm.error?.code === 'invalid_reset_link'
      ? 'This link has expired or was already used. Ask for a new one.'
      : null

  return (
    <AuthLayout title="Choose a new password">
      {linkProblem ? (
        <div className="space-y-4">
          <Alert>{linkProblem}</Alert>
          <Button asChild className="w-full">
            <Link to="/forgot-password">Send a new link</Link>
          </Button>
        </div>
      ) : (
        <form
          onSubmit={form.handleSubmit(({ new_password }) =>
            confirm.mutate({ uid, token, new_password }),
          )}
          noValidate
          className="space-y-4"
        >
          {confirm.error && !confirm.error.fields.new_password && (
            <Alert>{confirm.error.message}</Alert>
          )}
          <Field label="New password" error={errors.new_password?.message}>
            {(p) => (
              <Input
                type="password"
                autoComplete="new-password"
                autoFocus
                {...p}
                {...form.register('new_password')}
              />
            )}
          </Field>
          <Field label="Repeat the new password" error={errors.confirm?.message}>
            {(p) => (
              <Input
                type="password"
                autoComplete="new-password"
                {...p}
                {...form.register('confirm')}
              />
            )}
          </Field>
          <Button type="submit" className="w-full" disabled={confirm.isPending}>
            Set password
          </Button>
        </form>
      )}
    </AuthLayout>
  )
}
