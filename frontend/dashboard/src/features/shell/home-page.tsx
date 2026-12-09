import { useSession } from '@/api/queries'
import { Card } from '@/components/ui/card'
import { useTitle } from '@/lib/use-title'

import { ispNav } from './nav'
import { PageHeader } from './placeholder-page'

const STATS = ['Revenue today', 'Active customers', 'Unmatched payments', 'Routers online']

export function HomePage() {
  useTitle('Home')
  const session = useSession().data
  const firstName = session?.user.full_name.split(' ')[0]

  return (
    <>
      <PageHeader
        title={firstName ? `Welcome, ${firstName}` : 'Welcome'}
        description={`${session?.tenant?.name ?? 'Your ISP'} is set up. Your numbers will appear here.`}
      />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {STATS.map((label) => (
          <Card key={label} className="p-5">
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="tabular mt-2 text-3xl font-semibold text-muted-foreground">—</p>
          </Card>
        ))}
      </div>
      <p className="mt-6 text-sm text-muted-foreground">
        These fill in once routers and payments are connected (phase {ispNav[0]?.comingIn?.phase}).
      </p>
    </>
  )
}
