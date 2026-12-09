import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, api, unwrap, type LoginResult, type Role, type Session } from './client'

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

export const staffKey = ['staff'] as const
export const invitationsKey = ['invitations'] as const
export const auditKey = ['audit'] as const

/** A new session replaces the cached one and drops other cached data (it may belong to
 * another ISP, or another person on a shared PC). */
function useApplySession() {
  const queryClient = useQueryClient()
  return (session: Session) => {
    queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== brandingKey[0] })
    queryClient.setQueryData(sessionKey, session)
  }
}

function useSessionMutation<TVars>(fn: (vars: TVars) => Promise<Session>) {
  const applySession = useApplySession()
  return useMutation({ mutationFn: fn, onSuccess: applySession })
}

/** Both login steps answer with a LoginResult: a session when done, or "two_factor" when a
 * code from the authenticator app (or a backup code) is needed next. */
function useLoginStep<TVars>(fn: (vars: TVars) => Promise<LoginResult>) {
  const applySession = useApplySession()
  return useMutation({
    mutationFn: fn,
    onSuccess: (result) => {
      if (result.session) applySession(result.session)
    },
  })
}

export function useLogin() {
  return useLoginStep((body: { email: string; password: string }) =>
    unwrap(api.POST('/api/v1/auth/login', { body })),
  )
}

export function useLoginCode() {
  return useLoginStep((code: string) =>
    unwrap(api.POST('/api/v1/auth/login/code', { body: { code } })),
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

// --- Two-factor login -----------------------------------------------------------------------

export function useStartTwoFactorSetup() {
  return useMutation({ mutationFn: () => unwrap(api.POST('/api/v1/auth/two-factor/setup')) })
}

/** Confirming turns two-factor login on; the session is refetched so the guard lets them in. */
export function useConfirmTwoFactor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (code: string) =>
      unwrap(api.POST('/api/v1/auth/two-factor/confirm', { body: { code } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: sessionKey }),
  })
}

export function useRegenerateBackupCodes() {
  return useMutation({
    mutationFn: (code: string) =>
      unwrap(api.POST('/api/v1/auth/two-factor/backup-codes', { body: { code } })),
  })
}

// --- Invitations (the invited person) -------------------------------------------------------

export function useInvitation(token: string) {
  return useQuery({
    queryKey: ['invitation', token],
    queryFn: () => unwrap(api.POST('/api/v1/auth/invitation', { body: { token } })),
    enabled: Boolean(token),
    retry: false,
    staleTime: Infinity,
  })
}

export function useAcceptInvitation() {
  return useMutation({
    mutationFn: (body: { token: string; password: string; full_name?: string }) =>
      unwrap(api.POST('/api/v1/auth/invitation/accept', { body })),
  })
}

// --- The ISP's team ---------------------------------------------------------------------------

export function useStaff() {
  return useQuery({
    queryKey: staffKey,
    queryFn: () => unwrap(api.GET('/api/v1/staff', { params: { query: { page_size: 100 } } })),
  })
}

export function useInvitations() {
  return useQuery({
    queryKey: invitationsKey,
    queryFn: () =>
      unwrap(api.GET('/api/v1/staff/invitations', { params: { query: { page_size: 100 } } })),
  })
}

/** Team changes refresh the team, the invitations and the audit log (each is recorded). */
function useTeamMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all(
        [staffKey, invitationsKey, auditKey].map((queryKey) =>
          queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  })
}

export function useInvite() {
  return useTeamMutation((body: { email: string; role: Role }) =>
    unwrap(api.POST('/api/v1/staff/invitations', { body })),
  )
}

export function useInvitationAction() {
  return useTeamMutation(({ id, action }: { id: string; action: 'resend' | 'revoke' }) =>
    unwrap(
      api.POST(`/api/v1/staff/invitations/{invitation_id}/${action}`, {
        params: { path: { invitation_id: id } },
      }),
    ),
  )
}

export function useChangeMember() {
  return useTeamMutation(({ id, ...body }: { id: string; role?: Role; is_active?: boolean }) =>
    unwrap(
      api.PATCH('/api/v1/staff/{membership_id}', {
        params: { path: { membership_id: id } },
        body,
      }),
    ),
  )
}

export function useResetMemberTwoFactor() {
  return useTeamMutation((id: string) =>
    unwrap(
      api.POST('/api/v1/staff/{membership_id}/reset-two-factor', {
        params: { path: { membership_id: id } },
      }),
    ),
  )
}

// --- Audit log --------------------------------------------------------------------------------

export type AuditFilters = { action?: string; since?: string; until?: string; page: number }

export function useAuditLog(filters: AuditFilters) {
  return useQuery({
    queryKey: [...auditKey, filters],
    queryFn: () =>
      unwrap(api.GET('/api/v1/audit', { params: { query: { ...filters, page_size: 25 } } })),
    placeholderData: keepPreviousData,
  })
}
