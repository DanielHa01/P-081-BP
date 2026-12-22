import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useScanReveal } from './use-scan-reveal';

function scanElement() {
  const element = document.createElement('section');
  vi.spyOn(element, 'getClientRects').mockReturnValue({ length: 1 } as DOMRectList);
  return element;
}

type Props = { element: HTMLElement | null; bookingId: string | null };
const run = (props: Props) => renderHook(({ element, bookingId }: Props) => useScanReveal(element, 'call-a', bookingId),
  { initialProps: props });
const advance = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'performance', 'requestAnimationFrame', 'cancelAnimationFrame'] });
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
});
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

describe('vehicle scan before a new confirmation', () => {
  it('does not start the 5 s countdown before the scan is painted', async () => {
    const { result, rerender } = run({ element: null, bookingId: 'fast' });
    await advance(8000);
    expect(result.current).toBeNull();
    rerender({ element: scanElement(), bookingId: 'fast' });
    // The hook waits for two animation frames after the scan mounts.
    await advance(32);
    await advance(4999);
    expect(result.current).toBeNull();
    await advance(1);
    expect(result.current).toBe('fast');
  });

  it('keeps the same scan clock while the result is pending and adds no delay to a slow result', async () => {
    const element = scanElement();
    const { result, rerender } = run({ element, bookingId: null });
    await advance(6500);
    expect(result.current).toBeNull();
    rerender({ element, bookingId: 'slow' });
    await advance(1);
    expect(result.current).toBe('slow');
  });

  it('starts again after a failed attempt leaves the scan', async () => {
    const { result, rerender } = run({ element: scanElement(), bookingId: null });
    await advance(6000);
    rerender({ element: null, bookingId: null });
    expect(result.current).toBeNull();
    rerender({ element: scanElement(), bookingId: 'retry' });
    await advance(32 + 4999);
    expect(result.current).toBeNull();
    await advance(1);
    expect(result.current).toBe('retry');
  });
});
