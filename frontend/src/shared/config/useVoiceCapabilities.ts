import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '@/shared/api';
import { env } from './env';

export function useVoiceCapabilities() {
  const loopback = ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname);
  const configured = !env.demo && window.isSecureContext && (
    env.voiceWsOrigin.startsWith('wss:') ||
    (env.voiceWsOrigin.startsWith('ws:') && loopback && window.location.protocol === 'http:')
  );
  const query = useQuery({
    queryKey: ['voice-runtime-capabilities'],
    enabled: configured,
    refetchOnWindowFocus: 'always',
    refetchOnReconnect: 'always',
    queryFn: async ({ signal }) => {
      const value = await apiRequest('/ready', { signal, cache: 'no-store', timeoutMs: 3000, useAccessToken: false }) as {
        status?: unknown; capabilities?: { human_audio_available?: unknown; ai_voice_available?: unknown; ai_voice_transport?: unknown; voice_endpoint_origin?: unknown };
      };
      return value.status === 'ready' && value.capabilities?.voice_endpoint_origin === env.voiceWsOrigin ? value.capabilities : {};
    },
  });
  const ai = configured && !query.isError && query.data?.ai_voice_available === true;
  return {
    human: configured && !query.isError && query.data?.human_audio_available === true,
    ai,
    liveKit: ai && query.data?.ai_voice_transport === 'LIVEKIT',
    refreshing: query.isFetching,
    retry: () => { if (configured) void query.refetch(); },
    configured,
  };
}
