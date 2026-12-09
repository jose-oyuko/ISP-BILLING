import { expect, test } from '@playwright/test'

import { OWNER, demoPassword, freshCode, invitationLink, logIn } from './helpers'

/** With SCREENSHOTS_DIR set, also takes the phase report's screenshots of these screens. */
const shotsDir = process.env.SCREENSHOTS_DIR
const shot = (name: string) => ({ path: `${shotsDir}/${name}.png` })

test('an owner invites an admin, who joins, must set up two-factor login, then gets in', async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000)
  const email = `e2e-${Date.now()}@demo.example`
  const password = `${demoPassword()}-Joiner`

  // The owner invites them.
  await logIn(page, OWNER)
  await page.getByRole('link', { name: 'Settings' }).click()
  await expect(page).toHaveURL(/\/settings\/team$/)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Role').selectOption('admin')
  await page.getByRole('button', { name: 'Send invitation' }).click()
  await expect(page.getByText(`Invitation sent to ${email}.`)).toBeVisible()
  await expect(page.getByRole('cell', { name: email })).toBeVisible() // pending

  // They open the emailed link and join.
  const joiner = await (await browser.newContext()).newPage()
  await joiner.goto(await invitationLink(email))
  await expect(joiner.getByRole('heading', { name: 'Join Demo ISP' })).toBeVisible()
  if (shotsDir) await joiner.screenshot(shot('accept-invite'))
  await joiner.getByLabel('Your name').fill('Eve Tester')
  await joiner.getByLabel('Choose a password').fill(password)
  await joiner.getByLabel('Repeat the password').fill(password)
  await joiner.getByRole('button', { name: 'Accept invitation' }).click()
  await expect(joiner.getByText("You've joined Demo ISP.")).toBeVisible()

  // Logging in, an admin is sent to set up two-factor login and can't go around it.
  await joiner.getByRole('link', { name: 'Log in' }).click()
  await joiner.getByLabel('Email').fill(email)
  await joiner.getByLabel('Password').fill(password)
  await joiner.getByRole('button', { name: 'Log in' }).click()
  await expect(joiner).toHaveURL(/\/setup-two-factor/)
  await joiner.goto('/payments')
  await expect(joiner).toHaveURL(/\/setup-two-factor\?next=%2Fpayments/)

  await joiner.getByRole('button', { name: 'Set up' }).click()
  await expect(joiner.getByAltText('QR code for your authenticator app')).toBeVisible({
    timeout: 15_000,
  })
  if (shotsDir) await joiner.screenshot(shot('setup-two-factor'))
  await joiner.getByText("Can't scan it?").click()
  const secret = (await joiner.getByTestId('setup-key').textContent())!.trim()
  await joiner.getByLabel('Code').fill(await freshCode(secret))
  await joiner.getByRole('button', { name: 'Turn on' }).click()
  await expect(
    joiner.getByRole('list', { name: 'Backup codes' }).getByRole('listitem'),
  ).toHaveCount(10)
  if (shotsDir) await joiner.screenshot(shot('backup-codes'))
  await joiner.getByLabel("I've saved my backup codes").check()
  await joiner.getByRole('button', { name: 'Continue' }).click()
  await expect(joiner).toHaveURL(/\/payments$/)
  await expect(joiner.getByRole('heading', { name: 'Payments' })).toBeVisible()

  // Next time, the password alone isn't enough.
  await joiner.getByRole('button', { name: 'Your account' }).click()
  await joiner.getByRole('menuitem', { name: 'Log out' }).click()
  await logIn(joiner, email, { password, secret })
  await joiner.close()

  // The owner sees them on the team with two-factor on, and in the audit log; then tidies up.
  await page.reload()
  const row = page.getByRole('row').filter({ hasText: email })
  await expect(row.getByText('On', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Audit log' }).click()
  await expect(page.getByRole('cell', { name: 'Joined the team' }).first()).toBeVisible()
  await page.getByRole('link', { name: 'Team' }).click()
  await row.getByRole('button', { name: 'Deactivate' }).click()
  await row.getByRole('button', { name: 'Yes' }).click()
  await expect(row.getByText('Deactivated')).toBeVisible()
})
