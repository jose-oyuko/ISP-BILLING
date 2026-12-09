import { useEffect } from 'react'

import { useProductName } from '@/lib/use-product-name'

/** Sets the browser tab title: "Page · Product". */
export function useTitle(page: string) {
  const product = useProductName()
  useEffect(() => {
    document.title = page ? `${page} · ${product}` : product
  }, [page, product])
}
