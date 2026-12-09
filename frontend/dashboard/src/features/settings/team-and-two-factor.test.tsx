import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { NOT_LOGGED_IN, mockApi, renderApp, session } from '@/test/utils'

import { describe as describeEntry } from './audit-describe'

const branding = { body: { product_name: 'Lipa WiFi' } }
const managers = ['tenant.view', 'staff.view', 'staff.manage', 'audit.view']

beforeEach(() => {
  document.cookie = 'csrftoken=t; path=/'
})

function apiError(code: string, message: string, status = 400) {
  return { status, body: { error: { code, message, fields: {} } } }
}

async function bodyOf(request: Request) {
  return JSON.parse(await request.clone().text())
}

describe('two-factor login', () => {
  it('asks for a code after the password, then logs in', async () => {
    let loggedIn = false
    const calls = mockApi({
      'GET /api/v1/auth/me': () => (loggedIn ? { body: session() } : NOT_LOGGED_IN),
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/login': { body: { next_step: 'two_factor', session: null } },
      'POST /api/v1/auth/login/code': () => {
        loggedIn = true
        return { body: { next_step: 'done', session: session() } }
      },
    })
    const router = renderApp('/login?next=%2Fpayments')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Email'), 'mary@example.com')
    await user.type(screen.getByLabelText('Password'), 'Correct-Horse-Battery-9')
    await user.click(screen.getByRole('button', { name: 'Log in' }))

    await user.type(await screen.findByLabelText('Code'), '123456')
    await user.click(screen.getByRole('button', { name: 'Continue' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/payments'))
    const codeCall = calls.find((c) => c.url.endsWith('/auth/login/code'))
    expect(await bodyOf(codeCall!)).toEqual({ code: '123456' })
  })

  it('explains a wrong code and starts over when the step has expired', async () => {
    let attempts = 0
    mockApi({
      'GET /api/v1/auth/me': NOT_LOGGED_IN,
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/login': { body: { next_step: 'two_factor', session: null } },
      'POST /api/v1/auth/login/code': () =>
        ++attempts === 1
          ? apiError('invalid_two_factor_code', "That code isn't right.")
          : apiError('two_factor_expired', 'That took too long. Log in again.'),
    })
    renderApp('/login')
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Email'), 'mary@example.com')
    await user.type(screen.getByLabelText('Password'), 'x')
    await user.click(screen.getByRole('button', { name: 'Log in' }))

    await user.type(await screen.findByLabelText('Code'), '000000')
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("That code isn't right.")
    expect(screen.getByLabelText('Code')).toHaveValue('')

    await user.type(screen.getByLabelText('Code'), '111111')
    await user.click(screen.getByRole('button', { name: 'Continue' }))
    await user.click(await screen.findByRole('button', { name: 'Log in again' }))
    expect(await screen.findByLabelText('Password')).toBeInTheDocument()
  })

  it('sends an owner without it to set it up, and nowhere else', async () => {
    let enabled = false
    mockApi({
      'GET /api/v1/auth/me': () => ({
        body: session({ two_factor: { enabled, required: true } }),
      }),
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/two-factor/setup': {
        body: {
          secret: 'JBSWY3DPEHPK3PXP',
          otpauth_uri: 'otpauth://totp/x',
          qr_code: 'data:image/svg+xml;base64,PHN2Zy8+',
        },
      },
      'POST /api/v1/auth/two-factor/confirm': () => {
        enabled = true
        return { body: { backup_codes: ['aaaaa-bbbbb', 'ccccc-ddddd'] } }
      },
    })
    const router = renderApp('/payments')
    const user = userEvent.setup()

    await waitFor(() => expect(router.state.location.pathname).toBe('/setup-two-factor'))
    expect(await screen.findByText(/needs two-factor login/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Set up' }))

    expect(await screen.findByAltText('QR code for your authenticator app')).toBeInTheDocument()
    expect(screen.getByTestId('setup-key')).toHaveTextContent('JBSWY3DPEHPK3PXP')
    await user.type(screen.getByLabelText('Code'), '12345')
    await user.click(screen.getByRole('button', { name: 'Turn on' }))
    expect(await screen.findByText('Enter the 6-digit code from the app.')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Code'), '6')
    await user.click(screen.getByRole('button', { name: 'Turn on' }))

    const codes = await screen.findByRole('list', { name: 'Backup codes' })
    expect(within(codes).getAllByRole('listitem')).toHaveLength(2)
    const go = screen.getByRole('button', { name: 'Continue' })
    expect(go).toBeDisabled()
    await user.click(screen.getByLabelText("I've saved my backup codes"))
    await user.click(go)
    await waitFor(() => expect(router.state.location.pathname).toBe('/payments'))
  })

  it("doesn't send people whose role doesn't need it", async () => {
    mockApi({
      'GET /api/v1/auth/me': {
        body: session({ role: 'support', two_factor: { enabled: false, required: false } }),
      },
      'GET /api/v1/branding': branding,
    })
    const router = renderApp('/payments')
    expect(await screen.findByRole('heading', { name: 'Payments' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/payments')
  })
})

describe('accepting an invitation', () => {
  const info = (account_exists: boolean) => ({
    body: {
      tenant_name: 'Kahawa Net',
      email: 'wanjiku@example.com',
      role: 'finance',
      account_exists,
    },
  })

  it('lets a new person choose a name and password', async () => {
    const calls = mockApi({
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/invitation': info(false),
      'POST /api/v1/auth/invitation/accept': { status: 204 },
    })
    const router = renderApp('/accept-invite?token=secret-token')
    const user = userEvent.setup()

    expect(await screen.findByRole('heading', { name: 'Join Kahawa Net' })).toBeInTheDocument()
    expect(router.state.location.search).toBe('') // the secret left the address bar
    expect(screen.getByText('Finance')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Your name'), 'Wanjiku Kamau')
    await user.type(screen.getByLabelText('Choose a password'), 'Long-Enough-Pass-1')
    await user.type(screen.getByLabelText('Repeat the password'), 'Long-Enough-Pass-1')
    await user.click(screen.getByRole('button', { name: 'Accept invitation' }))

    expect(await screen.findByText(/You've joined Kahawa Net/)).toBeInTheDocument()
    const accept = calls.find((c) => c.url.endsWith('/invitation/accept'))
    expect(await bodyOf(accept!)).toEqual({
      token: 'secret-token',
      password: 'Long-Enough-Pass-1',
      full_name: 'Wanjiku Kamau',
    })
  })

  it('asks someone with an account only for their password', async () => {
    mockApi({
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/invitation': info(true),
      'POST /api/v1/auth/invitation/accept': apiError(
        'invalid_credentials',
        "That isn't the password for this account.",
      ),
    })
    renderApp('/accept-invite?token=t')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Password'), 'wrong')
    expect(screen.queryByLabelText('Your name')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Accept invitation' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("That isn't the password")
  })

  it('explains a dead link', async () => {
    mockApi({
      'GET /api/v1/branding': branding,
      'POST /api/v1/auth/invitation': apiError('invitation_not_valid', 'gone'),
    })
    renderApp('/accept-invite?token=old')
    expect(await screen.findByRole('alert')).toHaveTextContent(/expired, was cancelled/)
  })
})

describe('team settings', () => {
  const member = (overrides: Record<string, unknown>) => ({
    id: 'm1',
    user_id: 'u1',
    email: 'mary@example.com',
    full_name: 'Mary Wanjiru',
    role: 'owner',
    is_active: true,
    last_login: '2026-12-01T07:30:00Z',
    two_factor_enabled: true,
    ...overrides,
  })
  const staff = {
    body: {
      count: 3,
      results: [
        member({}),
        member({ id: 'm2', user_id: 'u2', email: 'boss@example.com', full_name: 'Other Owner' }),
        member({
          id: 'm3',
          user_id: 'u3',
          email: 'otieno@example.com',
          full_name: 'Otieno',
          role: 'support',
          two_factor_enabled: false,
          last_login: null,
        }),
      ],
    },
  }

  it('lets an admin manage everyone but owners, and never themselves', async () => {
    mockApi({
      'GET /api/v1/auth/me': {
        body: session({
          role: 'admin',
          permissions: managers,
          user: { id: 'u9', email: 'a@x.co', full_name: 'Admin', is_platform_staff: false },
        }),
      },
      'GET /api/v1/branding': branding,
      'GET /api/v1/staff': staff,
      'GET /api/v1/staff/invitations': { body: { count: 0, results: [] } },
    })
    renderApp('/settings/team')

    expect(await screen.findByText('Otieno')).toBeInTheDocument()
    expect(screen.queryByLabelText('Role for Mary Wanjiru')).not.toBeInTheDocument()
    const role = screen.getByLabelText('Role for Otieno')
    const options = within(role)
      .getAllByRole('option')
      .map((o) => o.textContent)
    expect(options).not.toContain('Owner')
    expect(screen.getByLabelText('Role')).not.toHaveTextContent('Owner') // invite form too
  })

  it('deactivates someone only after a second click', async () => {
    const calls = mockApi({
      'GET /api/v1/auth/me': { body: session({ permissions: managers }) },
      'GET /api/v1/branding': branding,
      'GET /api/v1/staff': staff,
      'GET /api/v1/staff/invitations': { body: { count: 0, results: [] } },
      'PATCH /api/v1/staff/m3': { body: member({ id: 'm3', is_active: false }) },
    })
    renderApp('/settings/team')
    const user = userEvent.setup()

    expect(await screen.findByText('(you)')).toBeInTheDocument()
    const row = screen.getByText('Otieno').closest('tr')!
    await user.click(within(row).getByRole('button', { name: 'Deactivate' }))
    expect(calls.some((c) => c.method === 'PATCH')).toBe(false)
    await user.click(within(row).getByRole('button', { name: 'Yes' }))

    expect(await screen.findByText('Otieno can no longer log in to this ISP.')).toBeInTheDocument()
    const patch = calls.find((c) => c.method === 'PATCH')
    expect(await bodyOf(patch!)).toEqual({ is_active: false })
  })

  it('invites someone', async () => {
    const calls = mockApi({
      'GET /api/v1/auth/me': { body: session({ permissions: managers }) },
      'GET /api/v1/branding': branding,
      'GET /api/v1/staff': staff,
      'GET /api/v1/staff/invitations': { body: { count: 0, results: [] } },
      'POST /api/v1/staff/invitations': {
        status: 201,
        body: { id: 'i1', email: 'new@example.com', role: 'finance' },
      },
    })
    renderApp('/settings/team')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Email'), 'new@example.com')
    await user.selectOptions(screen.getByLabelText('Role'), 'finance')
    expect(screen.getByText('Payments, invoices and reports.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Send invitation' }))

    expect(await screen.findByText('Invitation sent to new@example.com.')).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST' && c.url.endsWith('/staff/invitations'))
    expect(await bodyOf(post!)).toEqual({ email: 'new@example.com', role: 'finance' })
  })

  it('hides settings from roles without them', async () => {
    mockApi({
      'GET /api/v1/auth/me': {
        body: session({ role: 'support', permissions: ['tenant.view'] }),
      },
      'GET /api/v1/branding': branding,
    })
    const router = renderApp('/settings/team')
    await waitFor(() => expect(router.state.location.pathname).toBe('/'))
    expect(screen.queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument()
  })
})

describe('audit log', () => {
  it('shows entries in plain words and filters by what happened', async () => {
    const calls = mockApi({
      'GET /api/v1/auth/me': { body: session({ permissions: managers }) },
      'GET /api/v1/branding': branding,
      'GET /api/v1/audit': {
        body: {
          count: 1,
          results: [
            {
              id: 'a1',
              created_at: '2026-12-01T07:30:00Z',
              action: 'staff.changed',
              actor: { id: 'u1', email: 'mary@example.com', full_name: 'Mary Wanjiru' },
              object_type: 'membership',
              object_id: 'm3',
              before: { email: 'otieno@example.com', role: 'support', is_active: true },
              after: { email: 'otieno@example.com', role: 'finance', is_active: true },
              details: {},
              ip: '198.51.100.7',
              user_agent: '',
              request_id: '',
            },
          ],
        },
      },
    })
    renderApp('/settings/audit')
    const user = userEvent.setup()

    expect(await screen.findByRole('cell', { name: 'Team member changed' })).toBeInTheDocument()
    expect(screen.getByText(/role Support → Finance/)).toBeInTheDocument()
    expect(screen.getByText('1 Dec 2026, 10:30')).toBeInTheDocument() // shown in EAT

    await user.selectOptions(screen.getByLabelText('What happened'), 'auth.login')
    await waitFor(() =>
      expect(calls.some((c) => new URL(c.url).searchParams.get('action') === 'auth.login')).toBe(
        true,
      ),
    )
  })

  it('describes logins with backup codes and failed logins', () => {
    const entry = (action: string, details: unknown) =>
      describeEntry({
        id: '',
        created_at: '',
        action,
        actor: null,
        object_type: '',
        object_id: '',
        before: null,
        after: null,
        details,
        ip: null,
        user_agent: '',
        request_id: '',
      })
    expect(entry('auth.login', { two_factor: 'backup_code' })).toBe('with a backup code')
    expect(entry('auth.login_failed', { reason: 'invalid_two_factor_code' })).toBe(
      'invalid two factor code',
    )
  })
})
