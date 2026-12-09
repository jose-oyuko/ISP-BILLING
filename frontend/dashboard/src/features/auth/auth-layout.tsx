import type { ReactNode } from 'react'

import { Logo } from '@/components/logo'
import { useProductName } from '@/lib/use-product-name'
import { Card } from '@/components/ui/card'

export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  const product = useProductName()
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-muted px-4 py-12">
      <div className="mb-8 flex items-center gap-2.5">
        <Logo className="size-9" />
        <span className="text-xl font-semibold">{product}</span>
      </div>
      <Card className="w-full max-w-sm shadow-sm">
        <h1 className="mb-6 text-2xl font-semibold">{title}</h1>
        {children}
      </Card>
    </main>
  )
}
