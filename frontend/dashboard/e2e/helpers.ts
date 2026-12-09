import { expect, type Page } from '@playwright/test'

export const OWNER = 'owner@demo.example'
export const STAFF = 'staff@demo.example'

export function demoPassword(): string {
  const password = process.env.DEMO_PASSWORD
  if (!password) throw new Error('Set DEMO_PASSWORD (the one given to create_demo_users).')
  return password
}

/** Log in. With `stay`, use the login page already open (keeping its ?next=). */
export async function logIn(page: Page, email: string, { stay = false } = {}) {
  if (!stay) await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(demoPassword())
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('button', { name: 'Your account' })).toBeVisible()
}
