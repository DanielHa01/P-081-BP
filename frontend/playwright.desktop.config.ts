import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/desktop',
  outputDir: './test-results/desktop',
  use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, reducedMotion: 'reduce' },
  webServer: [
    { command: 'npm run dev:live -- --port 5194', url: 'http://127.0.0.1:5194', env: { VITE_GSM_WEB_SESSION: '0' } },
    { command: 'npm run preview -- --port 4194', url: 'http://127.0.0.1:4194' },
    { command: 'npm run dev:demo -- --port 5195', url: 'http://127.0.0.1:5195', env: { VITE_QA_SCENARIO: 'booking_processing', VITE_QA_CONTROLS: '0' } },
  ],
});
