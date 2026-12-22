import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { expect, it, vi } from 'vitest';
import { useVoiceCapabilities } from './useVoiceCapabilities';

const { read } = vi.hoisted(() => ({ read: vi.fn() }));
vi.mock('@/shared/api', () => ({ apiRequest: read }));
vi.mock('./env', () => ({ env: { demo: false, voiceWsOrigin: 'wss://voice.example.test' } }));

it('fails closed when readiness fails and recovers to human-only after a retry', async () => {
  vi.stubGlobal('isSecureContext', true);
  read.mockRejectedValueOnce(new Error('Failed to fetch'))
    .mockResolvedValueOnce({ status: 'ready', capabilities: { human_audio_available: true, ai_voice_available: true, voice_endpoint_origin: 'wss://wrong.example.test' } })
    .mockResolvedValueOnce({ status: 'ready', capabilities: { human_audio_available: true, ai_voice_available: false, voice_endpoint_origin: 'wss://voice.example.test' } });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  }
  try {
    const { result } = renderHook(useVoiceCapabilities, { wrapper: Wrapper });
    await waitFor(() => expect(result.current.refreshing).toBe(false));
    expect(result.current.human).toBe(false);
    expect(result.current.ai).toBe(false);
    await act(async () => result.current.retry());
    await waitFor(() => expect(result.current.refreshing).toBe(false));
    expect(result.current.human).toBe(false);
    expect(result.current.ai).toBe(false);
    await act(async () => result.current.retry());
    await waitFor(() => expect(result.current.human).toBe(true));
    expect(result.current.ai).toBe(false);
    expect(read).toHaveBeenCalledTimes(3);
  } finally {
    client.clear();
    vi.unstubAllGlobals();
  }
});

it.each([
  ['ready', 'wss://voice.example.test', 'LIVEKIT', true],
  ['ready', 'wss://wrong.example.test', 'LIVEKIT', false],
  ['ready', 'wss://voice.example.test', undefined, false],
  ['unavailable', 'wss://voice.example.test', 'LIVEKIT', false],
])('selects LiveKit only from a matching ready runtime (%s %s %s)', async (status, origin, transport, expected) => {
  vi.stubGlobal('isSecureContext', true);
  read.mockReset();
  read.mockResolvedValue({
    status,
    capabilities: { human_audio_available: true, ai_voice_available: true, voice_endpoint_origin: origin, ai_voice_transport: transport },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  }
  try {
    const { result } = renderHook(useVoiceCapabilities, { wrapper: Wrapper });
    await waitFor(() => expect(result.current.refreshing).toBe(false));
    expect(result.current.liveKit).toBe(expected);
  } finally {
    client.clear();
    read.mockReset();
    vi.unstubAllGlobals();
  }
});
