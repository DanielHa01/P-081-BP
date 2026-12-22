import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { LiveKitVoiceTransport, type LiveKitCaptureSettings } from '../transport/LiveKitVoiceTransport';
import { callReducer, initialCallState } from './session';

/** One owner per QA screen, using the existing voice reducer and REST snapshot. */
export function useLiveKitQaSession(getCall: (id: string) => Promise<Record<string, unknown>>) {
  const [state, dispatch] = useReducer(callReducer, initialCallState);
  const [captureSettings, setCaptureSettings] = useState<LiveKitCaptureSettings | null>(null);
  const [cleanupUncertain, setCleanupUncertain] = useState(false);
  const [playbackBlocked, setPlaybackBlocked] = useState(false);
  const alive = useRef(false);
  const callId = useRef<string | null>(null);
  const [transport] = useState(() => new LiveKitVoiceTransport({ getCall,
    playoutDelaySeconds: import.meta.env.DEV &&
      new URLSearchParams(location.search).get('qaPlayoutDelay') === '10' ? 0.01 : undefined,
    onCaptureSettings: (settings) => { if (alive.current) setCaptureSettings(settings); },
    onPlaybackBlocked: (blocked) => { if (alive.current) setPlaybackBlocked(blocked); },
    onCleanupFailure: () => { if (alive.current) setCleanupUncertain(true); },
  }));
  useEffect(() => {
    alive.current = true;
    const unsubscribe = transport.onEvent((event) => { if (alive.current) dispatch({ type: 'event', event }); });
    return () => { alive.current = false; unsubscribe(); void transport.disconnect(); };
  }, [transport]);
  const start = useCallback(async (id: string) => {
    callId.current = id;
    dispatch({ type: 'start', callId: id });
    setCleanupUncertain(false); setPlaybackBlocked(false);
    try { await transport.connect({ callId: id }); }
    catch { if (alive.current) dispatch({ type: 'failure', message: 'Chưa thể mở phiên QA. Chờ cleanup rồi thử lại.' }); }
  }, [transport]);
  const stop = useCallback(() => {
    dispatch({ type: 'stop' });
    setPlaybackBlocked(false);
    return transport.disconnect();
  }, [transport]);
  const reconnect = useCallback(async () => {
    if (!callId.current) return;
    dispatch({ type: 'start', callId: callId.current });
    try { await transport.reconnect(callId.current); }
    catch { if (alive.current) dispatch({ type: 'failure', message: 'Chưa thể nối lại QA. Kết thúc cuộc gọi rồi mở cuộc gọi QA mới.' }); }
  }, [transport]);
  return { state, start, stop, reconnect, captureSettings, cleanupUncertain, playbackBlocked,
    resumeAudio: () => transport.resumeAudio(), stopPlayback: () => transport.stopPlayback(),
    setMicrophone: (enabled: boolean) => transport.setMicrophone(enabled) };
}
