import { describe, expect, it } from 'vitest'

import { mockApi } from '@/test/utils'

import { ApiError, api, toApiError, unwrap } from './client'

describe('CSRF', () => {
  it('sends the token from the cookie on unsafe requests', async () => {
    document.cookie = 'csrftoken=abc123; path=/'
    const calls = mockApi({ 'POST /api/v1/auth/logout': { status: 204 } })

    await unwrap(api.POST('/api/v1/auth/logout'))

    expect(calls).toHaveLength(1)
    expect(calls[0]!.headers.get('X-CSRFToken')).toBe('abc123')
  })

  it('fetches a token first when there is no cookie yet', async () => {
    const calls = mockApi({
      'GET /api/v1/auth/csrf': () => {
        document.cookie = 'csrftoken=fresh; path=/'
        return { body: { csrf_token: 'fresh' } }
      },
      'POST /api/v1/auth/logout': { status: 204 },
    })

    await unwrap(api.POST('/api/v1/auth/logout'))

    expect(calls.map((c) => new URL(c.url).pathname)).toEqual([
      '/api/v1/auth/csrf',
      '/api/v1/auth/logout',
    ])
    expect(calls[1]!.headers.get('X-CSRFToken')).toBe('fresh')
  })

  it('does not send it on safe requests', async () => {
    document.cookie = 'csrftoken=abc123; path=/'
    const calls = mockApi({ 'GET /api/v1/branding': { body: { product_name: 'X' } } })
    await unwrap(api.GET('/api/v1/branding'))
    expect(calls[0]!.headers.get('X-CSRFToken')).toBeNull()
  })
})

describe('errors', () => {
  it('turns the standard error shape into an ApiError', async () => {
    mockApi({
      'POST /api/v1/auth/login': {
        status: 400,
        body: {
          error: {
            code: 'invalid',
            message: 'Some fields are invalid.',
            fields: { email: ['Bad.'] },
          },
        },
      },
    })
    document.cookie = 'csrftoken=t; path=/'

    const error = await unwrap(
      api.POST('/api/v1/auth/login', { body: { email: 'x', password: 'y' } }),
    ).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 400, code: 'invalid', fields: { email: ['Bad.'] } })
  })

  it('gives a plain message for unexpected answers', () => {
    expect(toApiError(502, '<html>Bad gateway</html>')).toMatchObject({ code: 'server_error' })
    expect(toApiError(404, undefined).message).toMatch(/Something went wrong/)
  })

  it('explains network failures', async () => {
    const failing = Promise.reject(new TypeError('Failed to fetch'))
    await expect(unwrap(failing)).rejects.toMatchObject({ code: 'network' })
  })
})
