import { useCallback, useEffect, useRef, useState } from 'react';
import { useRideGateway } from '@/modules/booking';
import { useLiveKitQaSession } from '@/modules/voice';
import { env } from '@/shared/config';

function captureValue(value: boolean | number | undefined, unit = ''): string {
  if (value === undefined) return 'Không được báo cáo';
  if (typeof value === 'boolean') return value ? 'Bật' : 'Tắt';
  return `${value}${unit}`;
}

/** Isolated authenticated DEV entry. Never switches the customer's WS call. */
export function LiveKitQaPage() {
  const rides = useRideGateway();
  const voice = useLiveKitQaSession(rides.getCall);
  const [callId, setCallId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [closing, setClosing] = useState(false);
  const [message, setMessage] = useState('');
  const [pendingEnds, setPendingEnds] = useState(0);
  const alive = useRef(true);
  const generation = useRef(0);
  const ownedCall = useRef<{ id: string; endKey: string } | null>(null);
  const cleanupCalls = useRef(new Map<string, { id: string; endKey: string }>());
  const endOwnedCall = useCallback(async (call: { id: string; endKey: string }) => {
    cleanupCalls.current.set(call.id, call);
    if (alive.current) setPendingEnds(cleanupCalls.current.size);
    try {
      const result = await rides.endCall(call.id, 'CUSTOMER_ENDED', call.endKey);
      if (result.kind === 'OPERATION' || result.status !== 'ENDED') throw new Error('QA_END_UNCONFIRMED');
      cleanupCalls.current.delete(call.id);
      if (ownedCall.current === call) { ownedCall.current = null; if (alive.current) setCallId(null); }
    } catch { if (alive.current) setMessage('Chưa xác nhận kết thúc cuộc gọi QA. Bấm Kết thúc QA để đối soát lại cùng yêu cầu.'); }
    finally { if (alive.current) setPendingEnds(cleanupCalls.current.size); }
  }, [rides]);
  useEffect(() => {
    alive.current = true;
    const cleanup = cleanupCalls.current;
    return () => {
      alive.current = false; generation.current += 1;
      const call = ownedCall.current;
      if (call) cleanup.set(call.id, call);
      for (const pending of cleanup.values()) void endOwnedCall(pending);
    };
  }, [endOwnedCall]);
  const start = async () => {
    if (!env.liveKitQa || ownedCall.current || cleanupCalls.current.size || busy) return;
    const token = ++generation.current;
    setBusy(true); setMessage('');
    try {
      const call = await rides.createCall(crypto.randomUUID());
      const id = call.call_session_id;
      if (call.kind === 'OPERATION' || typeof id !== 'string' || call.status !== 'ACTIVE') throw new Error('QA_CALL_UNCONFIRMED');
      const owned = { id, endKey: crypto.randomUUID() };
      if (!alive.current || generation.current !== token) { await endOwnedCall(owned); return; }
      ownedCall.current = owned;
      setCallId(id);
      await voice.start(id);
    } catch { if (alive.current && generation.current === token) setMessage('Chưa mở được cuộc gọi QA. Kết quả chưa rõ cần đối soát với backend; không tự thử lại.'); }
    finally { if (alive.current && generation.current === token) setBusy(false); }
  };
  const stop = async () => {
    generation.current += 1; setBusy(false); setClosing(true);
    try {
      await voice.stop();
      const call = ownedCall.current;
      if (call) cleanupCalls.current.set(call.id, call);
      await Promise.all([...cleanupCalls.current.values()].map(endOwnedCall));
    } finally { if (alive.current) setClosing(false); }
  };
  const reconnect = async () => { setBusy(true); try { await voice.reconnect(); } finally { if (alive.current) setBusy(false); } };
  const ready = ['ready', 'listening', 'speaking'].includes(voice.state.phase) && !busy && !closing;
  if (!env.liveKitQa) return <main><h1>QA LiveKit chưa bật</h1></main>;
  return <main className="system-page">
    <h1>LiveKit · QA media nội bộ</h1>
    <p>Phiên QA gửi microphone và phát âm thanh của agent qua LiveKit. Màn gọi khách hàng vẫn dùng WebSocket.</p>
    <p role="status">Trạng thái: {voice.state.phase}</p>
    <p>Microphone: {voice.state.microphoneCapturing ? 'đang bật' : voice.state.microphoneEnabled ? 'đang xin quyền / mở mic' : 'đã tắt / nhả'}</p>
    {(message || voice.state.error) && <p role="alert">{message || voice.state.error}</p>}
    {voice.cleanupUncertain && <p role="alert">Media cục bộ đã dừng; chưa xác minh cleanup máy chủ. Lease hết hạn là cơ chế dự phòng.</p>}
    {voice.playbackBlocked && <p role="alert">Trình duyệt đang chặn phát âm thanh. Bấm Bật loa QA để tiếp tục.</p>}
    {voice.captureSettings && <dl aria-label="Cấu hình thu âm thực tế">
      <dt>Khử vọng (AEC)</dt><dd>{captureValue(voice.captureSettings.echoCancellation)}</dd>
      <dt>Giảm ồn (NS)</dt><dd>{captureValue(voice.captureSettings.noiseSuppression)}</dd>
      <dt>Tự điều chỉnh âm lượng (AGC)</dt><dd>{captureValue(voice.captureSettings.autoGainControl)}</dd>
      <dt>Tần số lấy mẫu</dt><dd>{captureValue(voice.captureSettings.sampleRate, ' Hz')}</dd>
      <dt>Số kênh</dt><dd>{captureValue(voice.captureSettings.channelCount)}</dd>
    </dl>}
    <div className="button-row">
      <button disabled={busy || closing || !!callId || pendingEnds > 0} onClick={() => { void start(); }}>Mở cuộc gọi QA mới</button>
      <button disabled={closing || (!busy && !callId && !pendingEnds)} onClick={() => { void stop(); }}>Kết thúc QA / hủy kết nối</button>
      <button disabled={!callId || busy || closing || pendingEnds > 0 || voice.state.phase === 'connecting'} onClick={() => { void reconnect(); }}>Reconnect QA</button>
      <button disabled={!ready} onClick={() => voice.setMicrophone(true)}>Bật mic QA</button>
      <button disabled={!callId} onClick={() => voice.setMicrophone(false)}>Tắt và nhả mic</button>
      <button disabled={!ready} onClick={() => { void voice.resumeAudio(); }}>Bật loa QA</button>
      <button disabled={!ready} onClick={voice.stopPlayback}>Tắt tiếng QA</button>
    </div>
  </main>;
}
