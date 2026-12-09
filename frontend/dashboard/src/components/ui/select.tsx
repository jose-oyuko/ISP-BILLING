import type { ComponentProps } from 'react'

import { cn } from '@/lib/utils'

/** A native select: accessible, works on every phone, and needs no extra library. */
export function Select({ className, ...props }: ComponentProps<'select'>) {
  return (
    <select
      className={cn(
        'h-10 w-full rounded-md border border-border bg-background px-3 text-base text-foreground aria-invalid:border-danger disabled:opacity-60',
        className,
      )}
      {...props}
    />
  )
}
