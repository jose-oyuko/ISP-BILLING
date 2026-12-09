import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { NOT_LOGGED_IN, mockApi, renderApp, session } from '@/test/utils'

import { safeNext } from '@/lib/safe-next'

const branding = { body: { product_name: 'Lipa WiFi' } }

describe('auth guard', () => {
  it('sends visitors to the login page and remembers where they were going', async () => {
    mockApi({ 'GET /api/v1/auth/me': NOT_LOGGED_IN, 'GET /api/v1/branding': branding })
    const router = renderApp('/payments')

    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Fpayments')
    expect(await screen.findByText('Lipa WiFi')).toBeInTheDocument()
  })

  it('shows the shell with the ISP name to a logged-in user', async () => {
    mockApi({ 'GET /api/v1/auth/me': { body: session() }, 'GET /api/v1/branding': branding })
    renderApp('/')

    expect(await screen.findByTestId('tenant-name')).toHaveTextContent('Kahawa Net')
    expect(screen.getByRole('heading', { name: 'Welcome, Mary' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Payments' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Branding' })).not.toBeInTheDocument()
  })

  it('asks people with several ISPs to choose one', async () => {
    const twoIsps = session({
      tenant: null,
      role: null,
      memberships: [
        { tenant_id: 't1', tenant_name: 'Kahawa Net', role: 'owner' },
        { tenant_id: 't2', tenant_name: 'Juja WiFi', role: 'support' },
      ],
    })
    mockApi({ 'GET /api/v1/auth/me': { body: twoIsps }, 'GET /api/v1/branding': branding })
    const router = renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Choose an ISP' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/select-isp')
    expect(screen.getByText('Juja WiFi')).toBeInTheDocument()
  })

  it('keeps ISP staff out of platform pages', async () => {
    mockApi({ 'GET /api/v1/auth/me': { body: session() }, 'GET /api/v1/branding': branding })
    const router = renderApp('/platform/branding')
    await waitFor(() => expect(router.state.location.pathname).toBe('/'))
  })

  it('takes platform staff without an ISP to the platform pages', async () => {
    const staff = session({
      tenant: null,
      role: null,
      memberships: [],
      user: { id: 'u2', email: 'ops@example.com', full_name: '', is_platform_staff: true },
    })
    mockApi({ 'GET /api/v1/auth/me': { body: staff }, 'GET /api/v1/branding': branding })
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Branding' })).toBeInTheDocument()
  })
})

describe('login', () => {
  it('logs in and goes where the person was heading', async () => {
    document.cookie = 'csrftoken=t; path=/'
    let loggedIn = false
    mockApi({
      'GET /api/v1/auth/me': () => (loggedIn ? { body: session() } : NOT_LOGGED_IN),
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/login': () => {
        loggedIn = true
        return { body: { next_step: 'done', session: session() } }
      },
    })
    const router = renderApp('/login?next=%2Fnetwork')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Email'), 'mary@example.com')
    await user.type(screen.getByLabelText('Password'), 'Correct-Horse-Battery-9')
    await user.click(screen.getByRole('button', { name: 'Log in' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/network'))
  })

  it("shows the API's message when login fails", async () => {
    document.cookie = 'csrftoken=t; path=/'
    mockApi({
      'GET /api/v1/auth/me': NOT_LOGGED_IN,
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/login': {
        status: 400,
        body: {
          error: {
            code: 'invalid_credentials',
            message: 'Email or password is incorrect.',
            fields: {},
          },
        },
      },
    })
    renderApp('/login')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Email'), 'mary@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Log in' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.')
  })

  it('checks the form before calling the API', async () => {
    const calls = mockApi({
      'GET /api/v1/auth/me': NOT_LOGGED_IN,
      'GET /api/v1/branding': branding,
    })
    renderApp('/login')
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Log in' }))

    expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })
})

describe('safeNext', () => {
  it.each([
    ['/payments', '/payments'],
    [null, '/'],
    ['https://evil.example', '/'],
    ['//evil.example', '/'],
    ['/\\evil.example', '/'],
    ['/\t/evil.example', '/'],
    ['/\n/x', '/'],
    ['/payments?page=2#top', '/payments?page=2#top'],
  ])('%s -> %s', (input, expected) => expect(safeNext(input)).toBe(expected))
})

describe('people with no ISP left', () => {
  it('are told so instead of being bounced around', async () => {
    const removed = session({ tenant: null, role: null, memberships: [] })
    mockApi({ 'GET /api/v1/auth/me': { body: removed }, 'GET /api/v1/branding': branding })
    const router = renderApp('/')

    expect(await screen.findByText(/no longer have access to any ISP/)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
  })
})

describe('logout', () => {
  async function openMenuAndLogOut() {
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Your account' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Log out' }))
  }

  it('ends the session and forgets cached data', async () => {
    document.cookie = 'csrftoken=t; path=/'
    let loggedIn = true
    mockApi({
      'GET /api/v1/auth/me': () => (loggedIn ? { body: session() } : NOT_LOGGED_IN),
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/logout': () => {
        loggedIn = false
        return { status: 204 }
      },
    })
    const router = renderApp('/')
    await openMenuAndLogOut()

    // Generous: the menu animation can be slow on a busy machine.
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'), { timeout: 3000 })
    expect(screen.queryByText('Kahawa Net')).not.toBeInTheDocument()
  })

  it('says so when it fails, and keeps the person logged in', async () => {
    document.cookie = 'csrftoken=t; path=/'
    mockApi({
      'GET /api/v1/auth/me': { body: session() },
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/logout': { status: 502, body: 'Bad gateway' },
    })
    const router = renderApp('/')
    await openMenuAndLogOut()

    expect(await screen.findByText(/Could not log out/)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
  })
})

describe('reset password page', () => {
  const visit = (path: string, confirmReply?: { status?: number; body?: unknown }) => {
    document.cookie = 'csrftoken=t; path=/'
    mockApi({
      'GET /api/v1/auth/me': NOT_LOGGED_IN,
      'GET /api/v1/branding': branding,
      ...(confirmReply ? { 'POST /api/v1/auth/password-reset/confirm': confirmReply } : {}),
    })
    renderApp(path)
  }

  async function submit(password = 'Brand-New-Secret-42') {
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('New password'), password)
    await user.type(screen.getByLabelText('Repeat the new password'), password)
    await user.click(screen.getByRole('button', { name: 'Set password' }))
  }

  it('explains a link without its parts', async () => {
    visit('/reset-password')
    expect(await screen.findByText(/expired or was already used/)).toBeInTheDocument()
  })

  it('sets the password', async () => {
    visit('/reset-password?uid=MQ&token=abc', { status: 204 })
    await submit()
    expect(await screen.findByText(/Your new password is set/)).toBeInTheDocument()
  })

  it('explains an expired link', async () => {
    visit('/reset-password?uid=MQ&token=old', {
      status: 400,
      body: { error: { code: 'invalid_reset_link', message: 'Expired.', fields: {} } },
    })
    await submit()
    expect(await screen.findByText(/expired or was already used/)).toBeInTheDocument()
  })

  it("shows the server's password rules on the field", async () => {
    visit('/reset-password?uid=MQ&token=abc', {
      status: 400,
      body: {
        error: {
          code: 'invalid',
          message: 'Choose a stronger password.',
          fields: { new_password: ['This password is too common.'] },
        },
      },
    })
    await submit('password1234')
    expect(await screen.findByText('This password is too common.')).toBeInTheDocument()
  })
})
