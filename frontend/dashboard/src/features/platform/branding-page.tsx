import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { useBranding, useUpdateBranding } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PageHeader } from '@/features/shell/placeholder-page'
import { useTitle } from '@/lib/use-title'

const schema = z.object({
  product_name: z.string().trim().min(1, 'Enter a name.').max(60, 'Use 60 characters or fewer.'),
})

/** Platform staff only (D-064): the name shown on the login page, in the dashboard and emails. */
export function BrandingPage() {
  useTitle('Branding')
  const branding = useBranding()
  const update = useUpdateBranding()
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { product_name: '' } })

  useEffect(() => {
    if (branding.data) form.reset({ product_name: branding.data.product_name })
  }, [branding.data, form])

  return (
    <>
      <PageHeader
        title="Branding"
        description="The product name every ISP and their staff see: on the login page, in the dashboard and in emails."
      />
      <Card className="max-w-xl">
        <form
          onSubmit={form.handleSubmit(({ product_name }) => update.mutate(product_name))}
          noValidate
          className="space-y-4"
        >
          {update.isSuccess && !form.formState.isDirty && <Alert tone="success">Saved.</Alert>}
          {update.error && <Alert>{update.error.message}</Alert>}
          <Field
            label="Product name"
            error={
              form.formState.errors.product_name?.message ?? update.error?.fields.product_name?.[0]
            }
            help="Every change is recorded in the audit log."
          >
            {(p) => <Input maxLength={60} {...p} {...form.register('product_name')} />}
          </Field>
          <div className="flex justify-end">
            <Button type="submit" disabled={update.isPending || branding.isPending}>
              Save
            </Button>
          </div>
        </form>
      </Card>
    </>
  )
}
