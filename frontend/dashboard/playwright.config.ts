import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end tests run against the real stack (docker compose up), with demo accounts from
 * `DEMO_PASSWORD=... python manage.py create_demo_users`. Set DEMO_PASSWORD here too.
 */
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
