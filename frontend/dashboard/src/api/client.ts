/**
 * The one way the dashboard talks to the API.
 *
 * - Types come from the generated schema (src/api/schema.d.ts, from backend/openapi.yaml).
 * - Session cookie auth: the browser sends the cookie; nothing is kept in localStorage (D-024).
 * - CSRF: every unsafe request carries the X-CSRFToken header, read fresh from the cookie
 *   (Django rotates it at login). If there is no cookie yet, it is fetched first.
 * - Errors: anything that isn't 2xx becomes an ApiError with the API's code and message.
 */
import createClient from 'openapi-fetch'

import type { components, paths } from './schema'

type Schemas = components['schemas']
export type Session = Schemas['Session']
export type Branding = Schemas['Branding']
export type LoginResult = Schemas['LoginResult']
export type Role = Schemas['RoleEnum']
export type StaffMember = Schemas['StaffMember']
export type Invitation = Schemas['Invitation']
export type InvitationInfo = Schemas['InvitationInfo']
export type TwoFactorSetup = Schemas['TwoFactorSetup']
export type AuditEntry = Schemas['AuditLog']

const CSRF_URL = '/api/v1/auth/csrf'
const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS'])

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: Record<string, string[]>

  constructor(status: number, code: string, message: string, fields = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

export function readCookie(name: string): string | undefined {
  const prefix = `${name}=`
  const match = document.cookie.split('; ').find((part) => part.startsWith(prefix))
  return match ? decodeURIComponent(match.slice(prefix.length)) : undefined
}

async function csrfToken(): Promise<string | undefined> {
  if (!readCookie('csrftoken')) {
    await globalThis.fetch(CSRF_URL, { credentials: 'same-origin' })
  }
  return readCookie('csrftoken')
}

export const api = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? '',
  credentials: 'same-origin',
  // Looked up on each call, so tests can replace fetch.
  fetch: (request) => globalThis.fetch(request),
})

api.use({
  async onRequest({ request }) {
    if (!SAFE_METHODS.has(request.method)) {
      const token = await csrfToken()
      if (token) request.headers.set('X-CSRFToken', token)
    }
    return request
  },
})

const GENERIC_MESSAGE = 'Something went wrong. Please try again.'

/** Turn a failed response's body into an ApiError, whatever shape it has. */
export function toApiError(status: number, body: unknown): ApiError {
  const error = (body as { error?: Partial<ApiError> } | undefined)?.error
  if (error && typeof error.code === 'string' && typeof error.message === 'string') {
    return new ApiError(status, error.code, error.message, error.fields ?? {})
  }
  return new ApiError(status, status >= 500 ? 'server_error' : 'error', GENERIC_MESSAGE)
}

/** Await an openapi-fetch call: return its data, or throw an ApiError. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let result: Awaited<typeof call>
  try {
    result = await call
  } catch {
    throw new ApiError(0, 'network', 'Could not reach the server. Check your connection.')
  }
  if (!result.response.ok) throw toApiError(result.response.status, result.error)
  return result.data as T
}

// Every query and mutation error in the app is an ApiError (unwrap() guarantees it).
declare module '@tanstack/react-query' {
  interface Register {
    defaultError: ApiError
  }
}
