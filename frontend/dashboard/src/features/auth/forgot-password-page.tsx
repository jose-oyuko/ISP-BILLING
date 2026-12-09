import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { useRequestPasswordReset } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'

const schema = z.object({ email: z.email('Enter a valid email address.') })

export function ForgotPasswordPage() {
  useTitle('Reset your password')
  const reset = useRequestPasswordReset()
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { email: '' } })

  return (
    <AuthLayout title="Reset your password">
      {reset.isSuccess ? (
        <div className="space-y-4">
          {/* The same message whether or not the account exists. */}
          <Alert tone="success">If that email has an account, a reset link is on its way.</Alert>
          <BackToLogin />
        </div>
      ) : (
        <form
          onSubmit={form.handleSubmit(({ email }) => reset.mutate(email))}
          noValidate
          className="space-y-4"
        >
          <p className="text-sm text-muted-foreground">
            Enter your email and we&apos;ll send you a link to choose a new password.
          </p>
          {reset.error && <Alert>{reset.error.message}</Alert>}
          <Field label="Email" error={form.formState.errors.email?.message}>
            {(p) => (
              <Input
                type="email"
                autoComplete="username"
                autoFocus
                {...p}
                {...form.register('email')}
              />
            )}
          </Field>
          <Button type="submit" className="w-full" disabled={reset.isPending}>
            Send reset link
          </Button>
          <BackToLogin />
        </form>
      )}
    </AuthLayout>
  )
}

function BackToLogin() {
  return (
    <p className="text-center text-sm">
      <Link to="/login" className="text-primary hover:underline">
        Back to log in
      </Link>
    </p>
  )
}
