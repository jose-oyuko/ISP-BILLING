import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Navigate, useNavigate, useSearchParams } from 'react-router'
import { z } from 'zod'

import { useConfirmTwoFactor, useSession, useStartTwoFactorSetup } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { safeNext } from '@/lib/safe-next'
import { useTitle } from '@/lib/use-title'

import { AuthLayout } from './auth-layout'
import { BackupCodes } from './backup-codes'

const schema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, 'Enter the 6-digit code from the app.'),
})

/** Turning on two-factor login (D-067). Owners, admins and platform staff are sent here until
 * it's on; anyone else can come here from the Security page. */
export function TwoFactorSetupPage() {
  useTitle('Set up two-factor login')
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))
  const session = useSession().data
  const start = useStartTwoFactorSetup()
  const confirm = useConfirmTwoFactor()
  const [saved, setSaved] = useState(false)
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { code: '' } })

  const codes = confirm.data?.backup_codes
  if (codes) {
    return (
      <AuthLayout title="Save your backup codes">
        <div className="space-y-4">
          <Alert tone="success">Two-factor login is on.</Alert>
          <BackupCodes codes={codes} />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={saved}
              onChange={(e) => setSaved(e.target.checked)}
              className="size-4 accent-primary"
            />
            I&apos;ve saved my backup codes
          </label>
          <Button className="w-full" disabled={!saved} onClick={() => navigate(next)}>
            Continue
          </Button>
        </div>
      </AuthLayout>
    )
  }

  // Already on (e.g. opened in a second tab): nothing to set up.
  if (session?.two_factor.enabled) return <Navigate to={next} replace />

  const setup = start.data
  return (
    <AuthLayout title="Set up two-factor login">
      {!setup ? (
        <div className="space-y-4">
          {session?.two_factor.required && (
            <Alert tone="info">
              Your role can move money and manage people, so it needs two-factor login. Set it up to
              continue.
            </Alert>
          )}
          <p className="text-sm text-muted-foreground">
            Each time you log in, you&apos;ll also enter a code from an authenticator app on your
            phone, such as Google Authenticator, Microsoft Authenticator or Authy. Install one
            first.
          </p>
          {start.error && <Alert>{start.error.message}</Alert>}
          <Button className="w-full" disabled={start.isPending} onClick={() => start.mutate()}>
            {start.isPending ? 'Starting…' : 'Set up'}
          </Button>
        </div>
      ) : (
        <form
          onSubmit={form.handleSubmit(({ code }) => confirm.mutate(code))}
          noValidate
          className="space-y-4"
        >
          <p className="text-sm text-muted-foreground">
            1. In your authenticator app, add an account and scan this code.
          </p>
          <img
            src={setup.qr_code}
            alt="QR code for your authenticator app"
            className="mx-auto size-48 rounded-md border border-border bg-background p-2"
          />
          <details className="text-sm">
            <summary className="cursor-pointer text-primary">Can&apos;t scan it?</summary>
            <p className="mt-2 text-muted-foreground">Enter this key in the app instead:</p>
            <code
              data-testid="setup-key"
              className="mt-1 block rounded-md bg-muted p-2 font-mono break-all"
            >
              {setup.secret}
            </code>
          </details>
          <p className="text-sm text-muted-foreground">2. Enter the 6-digit code the app shows.</p>
          {confirm.error && <Alert>{confirm.error.message}</Alert>}
          <Field label="Code" error={form.formState.errors.code?.message}>
            {(p) => (
              <Input
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                {...p}
                {...form.register('code')}
              />
            )}
          </Field>
          <Button type="submit" className="w-full" disabled={confirm.isPending}>
            {confirm.isPending ? 'Checking…' : 'Turn on'}
          </Button>
        </form>
      )}
    </AuthLayout>
  )
}
