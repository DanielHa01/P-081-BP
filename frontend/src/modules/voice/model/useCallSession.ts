import { useCallback, useEffect, useReducer, useRef } from "react";
import type { VoiceTransport } from "../transport/VoiceTransport";
import { callReducer, initialCallState, type CallAction } from "./session";

type Connection = {
  transport: VoiceTransport;
  unsubscribe: () => void;
};

function release(connection: Connection | null): void {
  if (!connection) return;
  try { connection.unsubscribe(); } catch { /* Continue releasing audio resources. */ }
  try { connection.transport.stopPlayback(); } catch { /* Continue cleanup. */ }
  try {
    void Promise.resolve(connection.transport.disconnect()).catch(() => {});
  } catch { /* Adapter cleanup must not block unmount or the next session. */ }
}

/** Call once in the owning screen/provider; pass its result to child controls. */
export function useCallSession(createTransport: () => VoiceTransport) {
  const [state, dispatch] = useReducer(callReducer, initialCallState);
  // Event bursts can arrive before React renders. Keep acceptance order synchronous.
  const latestState = useRef(initialCallState);
  const connection = useRef<Connection | null>(null);
  const generation = useRef(0);
  const mounted = useRef(true);
  const apply = useCallback((action: CallAction) => {
    latestState.current = callReducer(latestState.current, action);
    dispatch(action);
    return latestState.current;
  }, []);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      generation.current += 1;
      release(connection.current);
      connection.current = null;
    };
  }, []);

  const start = useCallback(async (existingCallId?: string) => {
    const token = ++generation.current;
    release(connection.current);
    connection.current = null;
    const callId = existingCallId ?? crypto.randomUUID();
    apply({ type: "start", callId });
    try {
      const transport = createTransport();
      const current: Connection = { transport, unsubscribe: () => {} };
      connection.current = current;
      current.unsubscribe = transport.onEvent((event) => {
        if (mounted.current && generation.current === token) {
          const next = apply({ type: "event", event });
          if (next.phase === "ended" || next.phase === "error") {
            generation.current += 1;
            release(current);
            connection.current = null;
          }
        }
      });
      await transport.connect({ callId });
      if (!mounted.current || generation.current !== token) release(current);
      // Readiness is confirmed only by a validated session.ready event.
    } catch {
      if (mounted.current && generation.current === token) {
        generation.current += 1;
        release(connection.current);
        connection.current = null;
        apply({ type: "failure", message: "Không thể mở phiên thoại. Vui lòng kiểm tra adapter/kết nối." });
      }
    }
  }, [apply, createTransport]);

  const stop = useCallback(() => {
    generation.current += 1;
    release(connection.current);
    connection.current = null;
    apply({ type: "stop" });
  }, [apply]);

  const interrupt = useCallback(async () => {
    const current = connection.current;
    const token = generation.current;
    if (!current) return;
    try {
      await current.transport.interrupt();
    } catch {
      if (mounted.current && generation.current === token) {
        release(current);
        connection.current = null;
        generation.current += 1;
        apply({ type: "failure", message: "Chưa xác nhận được ngắt lời. Phiên đã dừng để tránh phát âm thanh cũ." });
      }
    }
  }, [apply]);

  const setMicrophone = useCallback((enabled: boolean) => {
    connection.current?.transport.setMicrophone?.(enabled);
  }, []);

  const resumeAudio = useCallback(() => { void connection.current?.transport.resumeAudio?.(); }, []);

  return { state, start, stop, interrupt, setMicrophone, resumeAudio };
}
