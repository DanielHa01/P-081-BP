import { useEffect, useState } from 'react';

export const VEHICLE_SCAN_MIN_MS = 5000;

type ScanStart = { element: HTMLElement; callId: string; at: number };

/** Hold a fresh result until the scan has been on screen for the minimum. */
export function useScanReveal(element: HTMLElement | null, callId: string, bookingId: string | null) {
  const [start, setStart] = useState<ScanStart | null>(null);
  const [revealed, setRevealed] = useState<string | null>(null);

  useEffect(() => {
    if (!element || !callId) return;
    let frame = 0;
    const markPaint = () => {
      cancelAnimationFrame(frame);
      if (document.hidden || !element.getClientRects().length) return;
      frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => {
          if (document.hidden || !element.getClientRects().length) return;
          const at = performance.now();
          setStart(previous => previous?.element === element && previous.callId === callId
            ? previous : { element, callId, at });
        });
      });
    };
    markPaint();
    document.addEventListener('visibilitychange', markPaint);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener('visibilitychange', markPaint);
    };
  }, [element, callId]);

  useEffect(() => {
    if (!start || start.element !== element || start.callId !== callId || !bookingId || revealed === bookingId) return;
    const remaining = Math.max(0, VEHICLE_SCAN_MIN_MS - (performance.now() - start.at));
    const timer = window.setTimeout(() => setRevealed(bookingId), Math.ceil(remaining));
    return () => window.clearTimeout(timer);
  }, [start, element, callId, bookingId, revealed]);

  return bookingId === revealed ? revealed : null;
}
