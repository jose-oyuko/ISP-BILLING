/**
 * Screenshots for the phase report. Only runs with SCREENSHOTS_DIR set:
 *   SCREENSHOTS_DIR=../../docs/phase-reports/img/0.5 npx playwright test screenshots
 */
import { expect, test } from '@playwright/test'

import { OWNER, STAFF, logIn } from './helpers'

const dir = process.env.SCREENSHOTS_DIR
test.skip(!dir, 'SCREENSHOTS_DIR not set')

const shot = (name: string) => ({ path: `${dir}/${name}.png`, fullPage: false })

test('desktop', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 820 })
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible()
  await page.screenshot(shot('login'))

  await page.goto('/forgot-password')
  await page.screenshot(shot('forgot-password'))

  await logIn(page, OWNER)
  await expect(page.getByRole('heading', { name: /Welcome/ })).toBeVisible()
  await page.screenshot(shot('home'))

  await page.getByRole('link', { name: 'Payments' }).click()
  await page.screenshot(shot('placeholder'))

  await page.getByRole('button', { name: 'Your account' }).click()
  await page.screenshot(shot('user-menu'))
})

test('platform branding', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 820 })
  await logIn(page, STAFF)
  await expect(page.getByLabel('Product name')).not.toHaveValue('')
  await page.screenshot(shot('branding'))
})

test('mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await logIn(page, OWNER)
  await page.screenshot(shot('mobile-home'))
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.screenshot(shot('mobile-menu'))
})
