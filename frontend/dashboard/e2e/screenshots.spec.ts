/**
 * Screenshots for a phase report. Only runs with SCREENSHOTS_DIR set:
 *   SCREENSHOTS_DIR=../../docs/phase-reports/img/0.6 npx playwright test screenshots
 */
import { expect, test } from '@playwright/test'

import { OWNER, STAFF, demoPassword, logIn } from './helpers'

const dir = process.env.SCREENSHOTS_DIR
test.skip(!dir, 'SCREENSHOTS_DIR not set')

const shot = (name: string) => ({ path: `${dir}/${name}.png`, fullPage: false })

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 820 })
})

test('login with two-factor', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(OWNER)
  await page.getByLabel('Password').fill(demoPassword())
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByLabel('Code')).toBeVisible()
  await page.screenshot(shot('login-code'))
})

test('team, audit log and security', async ({ page }) => {
  await logIn(page, OWNER)
  await page.goto('/settings/team')
  await expect(page.getByRole('heading', { name: 'Members' })).toBeVisible()
  await expect(page.getByText('(you)')).toBeVisible()
  await page.screenshot(shot('team'))

  await page.goto('/settings/audit')
  await expect(page.getByRole('cell').first()).toBeVisible()
  await page.screenshot(shot('audit-log'))

  await page.goto('/security')
  await expect(page.getByRole('heading', { name: 'Two-factor login' })).toBeVisible()
  await page.screenshot(shot('security'))
})

test('platform staff', async ({ page }) => {
  await logIn(page, STAFF)
  await expect(page.getByLabel('Product name')).not.toHaveValue('')
  await page.screenshot(shot('branding'))
})

test('mobile team page', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await logIn(page, OWNER)
  await page.goto('/settings/team')
  await expect(page.getByText('(you)')).toBeVisible()
  await page.screenshot(shot('mobile-team'))
})
