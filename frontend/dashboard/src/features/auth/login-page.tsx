import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'
import { z } from 'zod'

import type { LoginResult } from '@/api/client'
import { useLogin, useLoginCode, useSession } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { safeNext } from '@/lib/safe-next'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'

const passwordSchema = z.object({
  email: z.email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

const codeSchema = z.object({
  code: z.string().trim().min(6, 'Enter the 6-digit code, or a backup code.'),
})

export function LoginPage() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))
  const session = useSession()
  const [step, setStep] = useState<'password' | 'code'>('password')

  if (session.data) return <Navigate to={next} replace />

  const onResult = (result: LoginResult) => {
    if (result.next_step === 'two_factor') return setStep('code')
    const s = result.session
    navigate(s?.tenant || s?.user.is_platform_staff ? next : '/select-isp')
  }

  return step === 'password' ? (
    <PasswordStep onResult={onResult} />
  ) : (
    <CodeStep onResult={onResult} onRestart={() => setStep('password')} />
  )
}

function PasswordStep({ onResult }: { onResult: (r: LoginResult) => void }) {
  useTitle('Log in')
  const login = useLogin()
  const form = useForm({
    resolver: zodResolver(passwordSchema),
    defaultValues: { email: '', password: '' },
  })
  const { errors } = form.formState

  return (
    <AuthLayout title="Log in">
      <form
        onSubmit={form.handleSubmit((values) => login.mutate(values, { onSuccess: onResult }))}
        noValidate
        className="space-y-4"
      >
        {login.error && <Alert>{login.error.message}</Alert>}
        <Field label="Email" error={errors.email?.message}>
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
        <Field label="Password" error={errors.password?.message}>
          {(p) => (
            <Input
              type="password"
              autoComplete="current-password"
              {...p}
              {...form.register('password')}
            />
          )}
        </Field>
        <Button type="submit" className="w-full" disabled={login.isPending}>
          {login.isPending ? 'Logging in…' : 'Log in'}
        </Button>
        <p className="text-center text-sm">
          <Link to="/forgot-password" className="text-primary hover:underline">
            Forgot your password?
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}

/** The second step (D-067): a code from the authenticator app, or a one-time backup code. */
function CodeStep({
  onResult,
  onRestart,
}: {
  onResult: (r: LoginResult) => void
  onRestart: () => void
}) {
  useTitle('Two-factor login')
  const verify = useLoginCode()
  const form = useForm({ resolver: zodResolver(codeSchema), defaultValues: { code: '' } })
  const expired = verify.error?.code === 'two_factor_expired'

  return (
    <AuthLayout title="Two-factor login">
      <form
        onSubmit={form.handleSubmit(({ code }) =>
          verify.mutate(code, {
            onSuccess: onResult,
            onError: () => form.setValue('code', ''),
          }),
        )}
        noValidate
        className="space-y-4"
      >
        <p className="text-sm text-muted-foreground">
          Open your authenticator app and enter the code it shows. No phone? Use one of your backup
          codes.
        </p>
        {verify.error && <Alert>{verify.error.message}</Alert>}
        {expired ? (
          <Button type="button" className="w-full" onClick={onRestart}>
            Log in again
          </Button>
        ) : (
          <>
            <Field label="Code" error={form.formState.errors.code?.message}>
              {(p) => (
                <Input
                  autoComplete="one-time-code"
                  autoCapitalize="none"
                  spellCheck={false}
                  maxLength={20}
                  autoFocus
                  {...p}
                  {...form.register('code')}
                />
              )}
            </Field>
            <Button type="submit" className="w-full" disabled={verify.isPending}>
              {verify.isPending ? 'Checking…' : 'Continue'}
            </Button>
            <p className="text-center text-sm">
              <Button type="button" variant="link" onClick={onRestart}>
                Use a different account
              </Button>
            </p>
          </>
        )}
      </form>
    </AuthLayout>
  )
}
