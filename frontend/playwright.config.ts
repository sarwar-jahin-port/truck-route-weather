import { defineConfig } from '@playwright/test'

/** Tests the built app in Chrome, which is on developer machines and on GitHub's. */
export default defineConfig({
  testDir: 'e2e',
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:4173',
    channel: 'chrome',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'app', testIgnore: /speed/ },
    // On its own after the rest, because other tests would take processor time from it.
    { name: 'speed', testMatch: /speed/, dependencies: ['app'] },
  ],
  webServer: {
    command: 'npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: false,
  },
})
