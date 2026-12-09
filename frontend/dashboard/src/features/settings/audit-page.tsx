import { useSearchParams } from 'react-router'

import { useAuditLog } from '@/api/queries'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th } from '@/components/ui/table'
import { formatDateTime, startOfDayEat, startOfNextDayEat } from '@/lib/format'
import { useTitle } from '@/lib/use-title'

import { ACTIONS, describe } from './audit-describe'

const PAGE_SIZE = 25

/** The ISP's audit log (D-063): read-only, newest first, kept for ever. Filters live in the
 * URL so a view can be shared or bookmarked. */
export function AuditPage() {
  useTitle('Audit log')
  const [params, setParams] = useSearchParams()
  const action = params.get('action') ?? ''
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const page = Math.max(1, Number(params.get('page')) || 1)

  const log = useAuditLog({
    action: action || undefined,
    since: from ? startOfDayEat(from) : undefined,
    until: to ? startOfNextDayEat(to) : undefined,
    page,
  })

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    next.delete('page')
    setParams(next, { replace: true })
  }
  const goTo = (p: number) => {
    const next = new URLSearchParams(params)
    next.set('page', String(p))
    setParams(next)
  }

  const count = log.data?.count ?? 0
  const pages = Math.max(1, Math.ceil(count / PAGE_SIZE))

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="What happened">
          {(p) => (
            <Select {...p} value={action} onChange={(e) => setFilter('action', e.target.value)}>
              <option value="">Everything</option>
              {Object.entries(ACTIONS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="From">
          {(p) => (
            <Input
              type="date"
              {...p}
              value={from}
              max={to || undefined}
              onChange={(e) => setFilter('from', e.target.value)}
            />
          )}
        </Field>
        <Field label="To">
          {(p) => (
            <Input
              type="date"
              {...p}
              value={to}
              min={from || undefined}
              onChange={(e) => setFilter('to', e.target.value)}
            />
          )}
        </Field>
      </div>

      {log.isError ? (
        <Alert>{log.error.message}</Alert>
      ) : (
        <Table aria-busy={log.isFetching}>
          <thead>
            <tr>
              <Th>When (EAT)</Th>
              <Th>Who</Th>
              <Th>What</Th>
              <Th>Details</Th>
            </tr>
          </thead>
          <tbody>
            {log.isPending &&
              Array.from({ length: 5 }, (_, i) => (
                <tr key={i} aria-hidden>
                  {Array.from({ length: 4 }, (_, j) => (
                    <Td key={j}>
                      <Skeleton className="h-5 w-full" />
                    </Td>
                  ))}
                </tr>
              ))}
            {log.data?.results.map((entry) => (
              <tr key={entry.id}>
                <Td className="whitespace-nowrap">{formatDateTime(entry.created_at)}</Td>
                <Td>{entry.actor ? entry.actor.full_name || entry.actor.email : 'System'}</Td>
                <Td>{ACTIONS[entry.action] ?? entry.action}</Td>
                <Td className="text-muted-foreground">{describe(entry)}</Td>
              </tr>
            ))}
            {log.data?.results.length === 0 && (
              <tr>
                <Td colSpan={4} className="py-10 text-center text-muted-foreground">
                  Nothing recorded{action || from || to ? ' for these filters' : ' yet'}.
                </Td>
              </tr>
            )}
          </tbody>
        </Table>
      )}

      {count > PAGE_SIZE && (
        <div className="flex items-center justify-between text-sm">
          <span className="text-muted-foreground">
            Page {page} of {pages} · {count} entries
          </span>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={page <= 1}
              onClick={() => goTo(page - 1)}
            >
              Previous
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={page >= pages}
              onClick={() => goTo(page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
