import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { useRegenerateBackupCodes, useSession } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { BackupCodes } from '@/features/auth/backup-codes'
import { PageHeader } from '@/features/shell/placeholder-page'
import { useTitle } from '@/lib/use-title'

const schema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, 'Enter the 6-digit code from your app.'),
})

/** The person's own login security. Every user has this page, including platform staff. */
export function SecurityPage() {
  useTitle('Security')
  const twoFactor = useSession().data?.two_factor

  return (
    <>
      <PageHeader title="Security" description="How you log in." />
      <Card className="max-w-xl space-y-4">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-lg font-semibold">Two-factor login</h2>
          {twoFactor?.enabled ? <Badge tone="success">On</Badge> : <Badge>Off</Badge>}
        </div>
        {twoFactor?.enabled ? (
          <NewBackupCodes />
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              Protect your account with a code from your phone each time you log in.
            </p>
            <Button asChild>
              <Link to="/setup-two-factor?next=%2Fsecurity">Set up two-factor login</Link>
            </Button>
          </>
        )}
      </Card>
    </>
  )
}

function NewBackupCodes() {
  const regenerate = useRegenerateBackupCodes()
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { code: '' } })

  if (regenerate.data) {
    return (
      <>
        <Alert tone="success">New backup codes made. Your old ones no longer work.</Alert>
        <BackupCodes codes={regenerate.data.backup_codes} />
      </>
    )
  }

  return (
    <form
      onSubmit={form.handleSubmit(({ code }) =>
        regenerate.mutate(code, { onError: () => form.setValue('code', '') }),
      )}
      noValidate
      className="space-y-4"
    >
      <p className="text-sm text-muted-foreground">
        Used up your backup codes, or think someone saw them? Make a new set. The old ones stop
        working. Lost your phone? Ask an owner of your ISP to reset your two-factor login.
      </p>
      {regenerate.error && <Alert>{regenerate.error.message}</Alert>}
      <Field label="Code from your app" error={form.formState.errors.code?.message}>
        {(p) => (
          <Input
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            className="max-w-40"
            {...p}
            {...form.register('code')}
          />
        )}
      </Field>
      <Button type="submit" variant="secondary" disabled={regenerate.isPending}>
        Make new backup codes
      </Button>
    </form>
  )
}
