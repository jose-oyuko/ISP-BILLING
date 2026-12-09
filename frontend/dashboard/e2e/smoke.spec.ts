import { expect, test } from '@playwright/test'

import { OWNER, STAFF, logIn } from './helpers'

test('an ISP owner logs in, sees the shell, moves around and logs out', async ({ page }) => {
  await page.goto('/payments')
  await expect(page).toHaveURL(/\/login\?next=%2Fpayments/)

  await logIn(page, OWNER, { stay: true })

  await expect(page).toHaveURL(/\/payments$/)
  await expect(page.getByTestId('tenant-name')).toHaveText('Demo ISP')
  await expect(page.getByRole('heading', { name: 'Payments' })).toBeVisible()

  await page.getByRole('link', { name: 'Home' }).click()
  await expect(page.getByRole('heading', { name: 'Welcome, Demo' })).toBeVisible()

  await page.getByRole('button', { name: 'Your account' }).click()
  await page.getByRole('menuitem', { name: 'Log out' }).click()
  await expect(page).toHaveURL(/\/login/)

  await page.goto('/')
  await expect(page).toHaveURL(/\/login/) // the session really ended
})

test('a wrong password is explained', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(OWNER)
  await page.getByLabel('Password').fill('not-the-password')
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('alert')).toHaveText('Email or password is incorrect.')
})

test('platform staff rename the product and everyone sees it', async ({ page, browser }) => {
  await logIn(page, STAFF)
  await expect(page.getByRole('heading', { name: 'Branding' })).toBeVisible()

  const name = page.getByLabel('Product name')
  await expect(name).not.toHaveValue('')
  const original = await name.inputValue()

  try {
    await name.fill('Smoke Test Name')
    await page.getByRole('button', { name: 'Save' }).click()
    await expect(page.getByText('Saved.')).toBeVisible()

    const visitor = await browser.newPage()
    await visitor.goto('/login')
    await expect(visitor.getByText('Smoke Test Name')).toBeVisible()
    await visitor.close()
  } finally {
    // Leave the product name as it was, even if the test failed (it may be a real dev stack).
    await name.fill(original)
    await page.getByRole('button', { name: 'Save' }).click()
    await expect(page.getByText('Saved.')).toBeVisible()
  }
})
