import { defineConfig, devices } from '@playwright/test';

const port = Number(process.env.GSM_DEMO_PORT ?? 5173);
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('GSM_DEMO_PORT must be a valid port');
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './tests/e2e',
  outputDir: './test-results/demo',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report/demo' }]],
  use: { baseURL: origin, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `npm run dev:demo -- --port ${port} --strictPort`, url: origin,
    reuseExistingServer: false,
    env: { VITE_QA_CONTROLS: '1' },
  },
});
