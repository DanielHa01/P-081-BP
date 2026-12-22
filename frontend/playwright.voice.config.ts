import { defineConfig, devices } from '@playwright/test';

const voiceEnv = {
  VITE_API_BASE_URL: 'http://127.0.0.1:58082',
  VITE_VOICE_WS_ORIGIN: 'ws://127.0.0.1:58082',
  VITE_GSM_WEB_SESSION: '0',
};

export default defineConfig({
  testDir: './tests/voice',
  outputDir: './test-results/voice',
  use: {
    ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 },
    baseURL: 'http://127.0.0.1:5188',
    trace: process.env.GSM_VERIFY_MAP_CANVAS === '1' ? 'off' : 'retain-on-failure',
    ...(process.env.GSM_RECORD_CALL_MOTION === '1' ? { video: { mode: 'on' as const, size: { width: 1440, height: 900 } } } : {}),
    launchOptions: {
      executablePath: process.env.GSM_CHROME_EXECUTABLE,
      args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
    },
  },
  projects: [
    { name: 'voice-wire', testMatch: '**/wire.spec.ts', grep: /@continuous/, use: { baseURL: 'http://127.0.0.1:5189' } },
    { name: 'voice-desktop', grepInvert: /@continuous/ },
  ],
  webServer: [
    {
      command: 'npm run dev:live -- --port 5188',
      url: 'http://127.0.0.1:5188',
      env: { ...voiceEnv, VITE_VOICE_TURN_TAKING: '0',
        ...(process.env.GSM_VERIFY_MAP_CANVAS === '1' ? {} : { VITE_VIETMAP_TILEMAP_KEY: '' }) },
    },
    {
      command: 'npm run dev:live -- --port 5189',
      url: 'http://127.0.0.1:5189',
      env: { ...voiceEnv, VITE_VOICE_TURN_TAKING: '1', VITE_VIETMAP_TILEMAP_KEY: '' },
    },
  ],
});
