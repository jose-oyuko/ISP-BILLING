import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'

import { routes } from '@/router'

type Reply = { status?: number; body?: unknown }

/** Replace fetch with canned API answers, keyed by "METHOD /path". Records every call. */
export function mockApi(replies: Record<string, Reply | (() => Reply)>) {
  const calls: Request[] = []
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request =
      input instanceof Request ? input : new Request(new URL(String(input), location.origin), init)
    calls.push(request)
    const key = `${request.method} ${new URL(request.url).pathname}`
    const found = replies[key]
    const reply = typeof found === 'function' ? found() : found
    if (!reply)
      return new Response(
        JSON.stringify({ error: { code: 'not_found', message: key, fields: {} } }),
        { status: 404 },
      )
    const status = reply.status ?? 200
    return new Response(status === 204 ? null : JSON.stringify(reply.body ?? {}), {
      status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fetchMock)
  return calls
}

export function renderApp(path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

export const NOT_LOGGED_IN = {
  status: 403,
  body: { error: { code: 'not_authenticated', message: 'Log in first.', fields: {} } },
}

export function session(overrides: Record<string, unknown> = {}) {
  return {
    user: {
      id: 'u1',
      email: 'mary@example.com',
      full_name: 'Mary Wanjiru',
      is_platform_staff: false,
    },
    tenant: { id: 't1', name: 'Kahawa Net', slug: 'kahawa', status: 'active' },
    role: 'owner',
    permissions: ['tenant.view'],
    memberships: [{ tenant_id: 't1', tenant_name: 'Kahawa Net', role: 'owner' }],
    two_factor: { enabled: true, required: true },
    ...overrides,
  }
}
