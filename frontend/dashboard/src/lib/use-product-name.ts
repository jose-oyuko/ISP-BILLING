import { useBranding } from '@/api/queries'

/** The product name set by platform staff (D-064), with the default while it loads. */
export function useProductName(): string {
  return useBranding().data?.product_name ?? 'ISP Billing'
}
