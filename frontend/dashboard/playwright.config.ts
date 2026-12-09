import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end tests run against the real stack (docker compose up, worker included: the tests
 * read invitation emails from its log), with demo accounts from
 * `DEMO_PASSWORD=... DEMO_TOTP_SECRET=... python manage.py create_demo_users`. Set both here too.
 */
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  // One at a time: the tests share the demo accounts, and each two-factor code works once.
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
