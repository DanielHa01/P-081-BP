import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/shared/api';
import type { SharedLocation, SupportObject } from '@/modules/handoff';
import { useLiveSupportLocation } from './useLiveSupportLocation';

type Update = Omit<SharedLocation, 'shared_at'>;
const initialTime = new Date('2026-12-01T00:00:00Z').getTime();
const receipt = (update: Update) => ({ ...update, shared_at: new Date().toISOString() });

function deferred() {
  let finish!: (value: SupportObject) => void;
  const promise = new Promise<SupportObject>((resolve) => { finish = resolve; });
  return { finish, promise };
}

function setupGeolocation() {
  let onFix: PositionCallback;
  let onRefresh: PositionCallback;
  let onError: PositionErrorCallback;
  let online = true;
  const watchPosition = vi.fn((success: PositionCallback, error: PositionErrorCallback) => {
    [onFix, onError] = [success, error];
    return 0;
  });
  const getCurrentPosition = vi.fn((success: PositionCallback) => { onRefresh = success; });
  const clearWatch = vi.fn();
  vi.stubGlobal('navigator', { geolocation: { watchPosition, clearWatch, getCurrentPosition }, get onLine() { return online; } });
  function position(lat: number, timestamp: number, accuracy: number) {
    return { coords: { latitude: lat, longitude: 105.85, accuracy }, timestamp } as GeolocationPosition;
  }
  function move(lat: number, timestamp = Date.now(), accuracy = 15) {
    onFix(position(lat, timestamp, accuracy));
  }
  function refresh(lat: number, timestamp = Date.now(), accuracy = 15) {
    onRefresh(position(lat, timestamp, accuracy));
  }
  function fail(code: number) {
    onError({ code } as GeolocationPositionError);
  }
  function connected(value: boolean) {
    online = value;
    window.dispatchEvent(new Event(value ? 'online' : 'offline'));
  }
  return { watchPosition, clearWatch, getCurrentPosition, move, refresh, fail, connected };
}

function setup() {
  const geo = setupGeolocation();
  const send = vi.fn<(id: string, update: Update, signal?: AbortSignal) => Promise<SupportObject>>(async (_id, update) => receipt(update));
  const onSent = vi.fn();
  const hook = renderHook(({ id }) => useLiveSupportLocation(id, send, onSent), { initialProps: { id: 'ticket-a' as string | null } });
  return { ...hook, geo, send, onSent };
}

describe('live support location', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'performance', 'setTimeout', 'clearTimeout'] });
    vi.setSystemTime(initialTime);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('requires opt-in and sends the first fix promptly, then the newest move at a bounded cadence', async () => {
    const { result, geo, send, onSent } = setup();
    const first = deferred();
    send.mockReturnValueOnce(first.promise);
    expect(geo.watchPosition).not.toHaveBeenCalled();
    act(() => {
      result.current.start();
      result.current.start();
      geo.move(21.03);
      geo.move(21.04, initialTime + 1);
      geo.move(21.05, initialTime + 2);
      geo.move(20.99, initialTime + 1);
    });
    expect(geo.watchPosition).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledTimes(1);
    expect(send.mock.calls[0][1].lat).toBe(21.03);
    expect(onSent).not.toHaveBeenCalled();
    await act(async () => { first.finish(receipt(send.mock.calls[0][1])); });
    expect(onSent).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(4_999); });
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(send.mock.calls.map(([owner, position]) => [owner, position.lat])).toEqual([['ticket-a', 21.03], ['ticket-a', 21.05]]);
    await act(async () => {
      geo.move(21.05);
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('backs off transient failures and retries an uncertain write with the same share ID', async () => {
    const { result, geo, send } = setup();
    send.mockRejectedValueOnce(new ApiError('network error'));
    await act(async () => { result.current.start(); geo.move(21.03); });
    expect(result.current.message).toContain('Đang thử lại');
    await act(async () => { await vi.advanceTimersByTimeAsync(4_999); });
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(send).toHaveBeenCalledTimes(2);
    expect(send.mock.calls[1][1]).toEqual(send.mock.calls[0][1]);
    expect(result.current.message).toContain('Đang chia sẻ');
  });

  it('coalesces moves while the server asks the client to wait before retrying', async () => {
    const { result, geo, send } = setup();
    send.mockRejectedValueOnce(new ApiError('rate limited', 429, undefined, undefined, true, undefined, 8));
    await act(async () => { result.current.start(); geo.move(21.03); });
    await act(async () => {
      geo.move(21.04, initialTime + 1);
      geo.move(21.05, initialTime + 2);
      await vi.advanceTimersByTimeAsync(7_999);
    });
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(send).toHaveBeenCalledTimes(2);
    expect(send.mock.calls[1][1].lat).toBe(21.05);
  });

  it('shares stationary fixes that materially improve accuracy or refresh the actual measurement time', async () => {
    const { result, geo, send } = setup();
    await act(async () => { result.current.start(); geo.move(21.03, initialTime, 205); });
    await act(async () => {
      geo.move(21.03, initialTime + 1, 204);
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => { geo.move(21.03, Date.now(), 199); });
    expect(send.mock.calls.map(([, update]) => update.accuracy_m)).toEqual([205, 199]);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000);
      geo.move(21.03, Date.now(), 100);
    });
    expect(send.mock.calls[2][1].accuracy_m).toBe(100);
    await act(async () => { await vi.advanceTimersByTimeAsync(45_000); });
    expect(send).toHaveBeenCalledTimes(3);
    await act(async () => { geo.move(21.03, Date.now(), 100); });
    expect(send).toHaveBeenCalledTimes(4);
    expect(send.mock.calls[3][1].measured_at_ms).toBe(initialTime + 55_000);
  });

  it('uses a more accurate stationary fix in place of a failed earlier write', async () => {
    const { result, geo, send } = setup();
    send.mockRejectedValueOnce(new ApiError('network error'));
    await act(async () => {
      result.current.start();
      geo.move(21.03, initialTime, 300);
      geo.move(21.03, initialTime + 1, 12);
      geo.move(21.03, initialTime + 2, 200);
    });
    await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });
    expect(send.mock.calls[1][1]).toMatchObject({ accuracy_m: 12, measured_at_ms: initialTime + 1 });
    expect(send.mock.calls[1][1].share_id).not.toBe(send.mock.calls[0][1].share_id);
  });

  it('can send a fresh stationary reading on demand even when the watch stays quiet', async () => {
    const { result, geo, send } = setup();
    await act(async () => { result.current.start(); geo.move(21.03); });
    await act(async () => {
      result.current.refresh();
      result.current.refresh();
      geo.refresh(21.03, initialTime + 1);
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(geo.watchPosition).toHaveBeenCalledTimes(1);
    expect(geo.getCurrentPosition).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledTimes(2);
    expect(send.mock.calls[1][1].measured_at_ms).toBe(initialTime + 1);
    act(() => { result.current.refresh(); result.current.stop(); geo.refresh(21.04); });
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('keeps only the newest fix while offline and skips fixes outside the API bounds', async () => {
    const { result, geo, send } = setup();
    act(() => {
      geo.connected(false);
      result.current.start(initialTime - 1000);
      geo.move(21, initialTime - 1000);
      geo.move(21, NaN);
      geo.move(21, initialTime + 10_001);
      geo.move(21, initialTime, -1);
      geo.move(21, initialTime, 100_001);
      geo.move(91, initialTime);
    });
    expect(result.current.message).toContain('Mất kết nối');
    await act(async () => { geo.connected(true); });
    expect(send).not.toHaveBeenCalled();
    act(() => {
      geo.connected(false);
      geo.move(21.03);
    });
    await act(async () => { await vi.advanceTimersByTimeAsync(120_001); });
    await act(async () => { geo.connected(true); });
    expect(send).not.toHaveBeenCalled();
    await act(async () => {
      geo.connected(false);
      geo.move(21.04);
      geo.move(21.05, Date.now() + 1);
      geo.connected(true);
    });
    expect(send).toHaveBeenCalledTimes(1);
    expect(send.mock.calls[0][1].lat).toBe(21.05);
  });

  it('aborts in-flight work, clears its watch and ignores queued fixes and receipts after Stop', async () => {
    const { result, geo, send, onSent } = setup();
    const first = deferred();
    send.mockReturnValueOnce(first.promise);
    act(() => {
      result.current.start();
      geo.move(21.03);
      geo.move(21.04, initialTime + 1);
      result.current.stop();
    });
    expect(result.current.running).toBe(false);
    expect(result.current.message).toContain('có thể xem vị trí đã gửi gần nhất');
    expect(send.mock.calls[0][2]?.aborted).toBe(true);
    expect(geo.clearWatch).toHaveBeenCalledExactlyOnceWith(0);
    await act(async () => {
      first.finish(receipt(send.mock.calls[0][1]));
      geo.move(21.05, initialTime + 2);
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(send).toHaveBeenCalledTimes(1);
    expect(onSent).not.toHaveBeenCalled();
  });

  it('requires fresh consent on a replacement handoff and clears the watch on terminal state and unmount', async () => {
    const { result, geo, send, rerender, unmount } = setup();
    act(() => { result.current.start(); });
    rerender({ id: 'ticket-b' });
    expect(geo.clearWatch).toHaveBeenCalledTimes(1);
    expect(result.current.running).toBe(false);
    act(() => { geo.move(21.03); });
    expect(send).not.toHaveBeenCalled();
    act(() => { result.current.start(); });
    rerender({ id: null });
    expect(geo.clearWatch).toHaveBeenCalledTimes(2);
    rerender({ id: 'ticket-b' });
    expect(result.current.running).toBe(false);
    expect(geo.watchPosition).toHaveBeenCalledTimes(2);
    act(() => { result.current.start(); });
    unmount();
    expect(geo.clearWatch).toHaveBeenCalledTimes(3);
  });

  it('stops when permission is denied or the server closes the call', async () => {
    const { result, geo, send } = setup();
    act(() => { result.current.start(); geo.fail(1); });
    expect(result.current.running).toBe(false);
    expect(result.current.message).toContain('Chưa được cấp quyền vị trí');
    expect(geo.clearWatch).toHaveBeenCalledTimes(1);
    expect(send).not.toHaveBeenCalled();
    send.mockRejectedValueOnce(new ApiError('closed', 409, 'CALL_NOT_ACTIVE'));
    await act(async () => { result.current.start(); geo.move(21.03); });
    expect(result.current.running).toBe(false);
    expect(result.current.message).toContain('Đã dừng chia sẻ trực tiếp');
    expect(geo.clearWatch).toHaveBeenCalledTimes(2);
  });

  it('offers a manual fallback on unsupported devices', () => {
    const send = vi.fn();
    vi.stubGlobal('navigator', { onLine: true });
    const { result } = renderHook(() => useLiveSupportLocation('ticket-a', send, vi.fn()));
    act(() => { result.current.start(); });
    expect(result.current.running).toBe(false);
    expect(result.current.message).toContain('Thiết bị không hỗ trợ định vị');
    expect(send).not.toHaveBeenCalled();
  });

  it('stops on leaving the document and waits for another opt-in after returning', () => {
    const { result, geo, send } = setup();
    act(() => {
      result.current.start();
      window.dispatchEvent(new Event('pagehide'));
      window.dispatchEvent(new Event('pageshow'));
      geo.move(21.03);
    });
    expect(result.current.running).toBe(false);
    expect(geo.clearWatch).toHaveBeenCalledTimes(1);
    expect(geo.watchPosition).toHaveBeenCalledTimes(1);
    expect(send).not.toHaveBeenCalled();
  });
});
