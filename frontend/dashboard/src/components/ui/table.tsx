import type { ComponentProps } from 'react'

import { cn } from '@/lib/utils'

/** Scrolls sideways on small screens rather than squashing columns. */
export function Table({ className, ...props }: ComponentProps<'table'>) {
  return (
    <div className="overflow-x-auto rounded-md border border-border">
      <table
        className={cn('w-full text-left text-sm [&_tbody_tr:last-child_td]:border-b-0', className)}
        {...props}
      />
    </div>
  )
}

export function Th({ className, ...props }: ComponentProps<'th'>) {
  return (
    <th
      scope="col"
      className={cn(
        'border-b border-border bg-muted px-4 py-2.5 text-xs font-medium whitespace-nowrap text-muted-foreground uppercase',
        className,
      )}
      {...props}
    />
  )
}

export function Td({ className, ...props }: ComponentProps<'td'>) {
  return <td className={cn('border-b border-border px-4 py-3 align-top', className)} {...props} />
}
