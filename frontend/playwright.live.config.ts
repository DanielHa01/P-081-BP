import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/live', outputDir: './test-results/live', fullyParallel: true, forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0, reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report/live' }]],
  use: { baseURL: 'http://127.0.0.1:5174', trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: { command: 'npm run dev:live -- --port 5174', url: 'http://127.0.0.1:5174', reuseExistingServer: false,
    env: { VITE_API_BASE_URL: 'http://localhost:8000', VITE_VIETMAP_TILEMAP_KEY: '', VITE_GSM_WEB_SESSION: '0',
      VITE_FIREBASE_WEB_API_KEY: '', VITE_FIREBASE_AUTH_DOMAIN: '', VITE_FIREBASE_PROJECT_ID: '' } },
});
