import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it('enables the customer staging transport independently of the developer route', async () => {
  vi.stubEnv('VITE_GSM_STAGING_LIVEKIT', '1');
  vi.stubEnv('VITE_QA_LIVEKIT', '0');
  const { env } = await import('./env');
  expect(env.stagingLiveKit).toBe(true);
  expect(env.liveKitQa).toBe(false);
});

it('keeps the customer staging transport off in an ordinary build', async () => {
  vi.stubEnv('VITE_GSM_STAGING_LIVEKIT', '0');
  const { env } = await import('./env');
  expect(env.stagingLiveKit).toBe(false);
});
