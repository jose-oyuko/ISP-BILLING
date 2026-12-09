import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, api, unwrap, type Session } from './client'

export const sessionKey = ['session'] as const
export const brandingKey = ['branding'] as const

/** The logged-in session, or null when nobody is logged in. */
export function useSession() {
  return useQuery({
    queryKey: sessionKey,
    queryFn: async (): Promise<Session | null> => {
      try {
        return await unwrap(api.GET('/api/v1/auth/me'))
      } catch (error) {
        if (error instanceof ApiError && error.code === 'not_authenticated') return null
        throw error
      }
    },
    staleTime: 60_000,
    retry: false,
  })
}

export function useBranding() {
  return useQuery({
    queryKey: brandingKey,
    queryFn: () => unwrap(api.GET('/api/v1/branding')),
    staleTime: 5 * 60_000,
  })
}

/** Mutations that return a new session replace the cached one, and drop other cached data
 * (it may belong to another ISP). */
function useSessionMutation<TVars>(fn: (vars: TVars) => Promise<Session>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (session) => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== brandingKey[0] })
      queryClient.setQueryData(sessionKey, session)
    },
  })
}

export function useLogin() {
  return useSessionMutation((body: { email: string; password: string }) =>
    unwrap(api.POST('/api/v1/auth/login', { body })),
  )
}

export function useSelectTenant() {
  return useSessionMutation((tenant_id: string) =>
    unwrap(api.POST('/api/v1/auth/tenant', { body: { tenant_id } })),
  )
}

/** Logged out only when the server says so: on a shared PC, "looks logged out" isn't enough.
 * Already logged out (e.g. the session expired) counts as success. */
export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      try {
        await unwrap(api.POST('/api/v1/auth/logout'))
      } catch (error) {
        if (!(error instanceof ApiError && error.code === 'not_authenticated')) throw error
      }
    },
    onSuccess: () => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== brandingKey[0] })
      queryClient.setQueryData(sessionKey, null)
    },
  })
}

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (email: string) =>
      unwrap(api.POST('/api/v1/auth/password-reset', { body: { email } })),
  })
}

export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: (body: { uid: string; token: string; new_password: string }) =>
      unwrap(api.POST('/api/v1/auth/password-reset/confirm', { body })),
  })
}

export function useUpdateBranding() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (product_name: string) =>
      unwrap(api.PATCH('/api/v1/branding', { body: { product_name } })),
    onSuccess: (branding) => queryClient.setQueryData(brandingKey, branding),
  })
}
