import { execFileSync } from 'node:child_process'
import { createHmac } from 'node:crypto'
import { fileURLToPath } from 'node:url'

import { expect, type Page } from '@playwright/test'

export const OWNER = 'owner@demo.example'
export const STAFF = 'staff@demo.example'

export function demoPassword(): string {
  const password = process.env.DEMO_PASSWORD
  if (!password) throw new Error('Set DEMO_PASSWORD (the one given to create_demo_users).')
  return password
}

/** The demo accounts' two-factor secret (DEMO_TOTP_SECRET given to create_demo_users). */
export function demoTotpSecret(): string {
  const secret = process.env.DEMO_TOTP_SECRET
  if (!secret) throw new Error('Set DEMO_TOTP_SECRET (the one given to create_demo_users).')
  return secret
}

// --- TOTP (RFC 6238), so the tests need no extra package --------------------------------------

function base32Decode(input: string): Buffer {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  let bits = ''
  for (const char of input.replace(/=+$/, '').toUpperCase()) {
    const value = alphabet.indexOf(char)
    if (value < 0) throw new Error('Not base32')
    bits += value.toString(2).padStart(5, '0')
  }
  const bytes = bits.match(/.{8}/g) ?? []
  return Buffer.from(bytes.map((b) => parseInt(b, 2)))
}

export function totp(secret: string, step: number): string {
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(step))
  const hmac = createHmac('sha1', base32Decode(secret)).update(counter).digest()
  const offset = hmac[hmac.length - 1]! & 0x0f
  const value = (hmac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000
  return value.toString().padStart(6, '0')
}

const currentStep = () => Math.floor(Date.now() / 30_000)
const lastStep = new Map<string, number>()

/** A code the server hasn't seen: each code works once (replay protection), so a second login
 * within 30 seconds uses the next step, which the server also accepts. */
export async function freshCode(secret: string): Promise<string> {
  let step = Math.max(currentStep(), (lastStep.get(secret) ?? 0) + 1)
  while (step > currentStep() + 1) {
    await new Promise((resolve) => setTimeout(resolve, 1_000))
    step = Math.max(currentStep(), (lastStep.get(secret) ?? 0) + 1)
  }
  lastStep.set(secret, step)
  return totp(secret, step)
}

// --- Logging in -------------------------------------------------------------------------------

type LogInOptions = { stay?: boolean; password?: string; secret?: string }

/** Log in, with the two-factor code when asked. With `stay`, use the login page already open
 * (keeping its ?next=). */
export async function logIn(page: Page, email: string, options: LogInOptions = {}) {
  if (!options.stay) await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(options.password ?? demoPassword())
  await page.getByRole('button', { name: 'Log in' }).click()

  const account = page.getByRole('button', { name: 'Your account' })
  const code = page.getByLabel('Code')
  await expect(account.or(code)).toBeVisible()
  if (await code.isVisible()) {
    const secret = options.secret ?? demoTotpSecret()
    for (let attempt = 0; attempt < 3; attempt++) {
      await code.fill(await freshCode(secret))
      const answer = page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/login/code'))
      await page.getByRole('button', { name: 'Continue' }).click()
      if ((await answer).ok()) break
      // A code spent by an earlier run of the tests: the next one will do.
    }
  }
  await expect(account).toBeVisible()
}

// --- Email ------------------------------------------------------------------------------------

const repoRoot = fileURLToPath(new URL('../../..', import.meta.url))

/** The invitation link from the newest email to `to`. In development, email goes to the Celery
 * worker's console log (EMAIL_BACKEND=console), so read it from there. */
export async function invitationLink(to: string): Promise<string> {
  for (let attempt = 0; attempt < 30; attempt++) {
    const logs = execFileSync('docker', ['compose', 'logs', '--no-color', 'worker'], {
      cwd: repoRoot,
      encoding: 'utf8',
      maxBuffer: 64 * 1024 * 1024,
    })
    const at = logs.lastIndexOf(`To: ${to}`)
    const link = at >= 0 ? /https?:\/\/\S+\/accept-invite\?token=[\w-]+/.exec(logs.slice(at)) : null
    if (link) return new URL(link[0]).pathname + new URL(link[0]).search
    await new Promise((resolve) => setTimeout(resolve, 1_000))
  }
  throw new Error(`No invitation email to ${to} in the worker log.`)
}
