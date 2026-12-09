import { Copy, Download } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { useProductName } from '@/lib/use-product-name'

/** Shown once, right after they are made: the server keeps only their hashes. */
export function BackupCodes({ codes }: { codes: string[] }) {
  const product = useProductName()
  const [copied, setCopied] = useState(false)
  const text = codes.join('\n')

  const copy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
  }

  const download = () => {
    const blob = new Blob([`${product} backup codes. Each works once.\n\n${text}\n`], {
      type: 'text/plain',
    })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = 'backup-codes.txt'
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        Keep these somewhere safe, away from your phone. Each one logs you in once if you lose your
        phone. They won&apos;t be shown again.
      </p>
      <ul
        aria-label="Backup codes"
        className="grid grid-cols-2 gap-2 rounded-md bg-muted p-4 font-mono text-sm"
      >
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="flex gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={copy}>
          <Copy /> {copied ? 'Copied' : 'Copy'}
        </Button>
        <Button type="button" variant="secondary" size="sm" onClick={download}>
          <Download /> Download
        </Button>
      </div>
    </div>
  )
}
