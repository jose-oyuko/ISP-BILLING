import { Construction } from 'lucide-react'

import { Card } from '@/components/ui/card'
import { useTitle } from '@/lib/use-title'

import type { NavItem } from './nav'

/** A section that a later phase builds. Says what will be here, so the shell is honest. */
export function PlaceholderPage({ item }: { item: NavItem }) {
  useTitle(item.label)
  return (
    <>
      <PageHeader title={item.label} />
      <Card className="flex flex-col items-center px-6 py-14 text-center">
        <span className="mb-4 flex size-12 items-center justify-center rounded-full bg-primary-soft text-primary">
          <Construction aria-hidden className="size-6" />
        </span>
        <p className="max-w-md text-foreground">{item.comingIn?.summary}</p>
        <p className="mt-2 text-sm text-muted-foreground">
          Coming in phase {item.comingIn?.phase}.
        </p>
      </Card>
    </>
  )
}

export function PageHeader({ title, description }: { title: string; description?: string }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {description && <p className="mt-1 text-muted-foreground">{description}</p>}
    </div>
  )
}

export function NotFoundPage() {
  useTitle('Page not found')
  return (
    <>
      <PageHeader
        title="Page not found"
        description="This page doesn't exist. Use the menu to find your way."
      />
    </>
  )
}
