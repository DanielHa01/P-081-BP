import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';

export type BookingRecovery = { actorId: string; callId: string; confirmationId: string; revision: number };
type PendingContextValue = { pending: boolean; setPending: (value: boolean) => void;
  bookingRecovery?: BookingRecovery; rememberBooking: (recovery: BookingRecovery) => void; forgetBooking: (actorId: string) => void;
  activeCalls: Record<string, string>; activeHandoffs: Record<string, string>;
  rememberCall: (actorId: string, callId: string | null) => void;
  rememberHandoff: (actorId: string, handoffId: string | null, callId?: string) => void };
const PendingContext = createContext<PendingContextValue | null>(null);

type TabSupport = { actorId: string; callId: string; handoffId: string };
const supportKey = 'gsm08:active-support';

// The tab keeps only opaque references. A restored session still reads both resources from the API.
function readTabSupport(): TabSupport | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(supportKey) ?? 'null');
    return value && typeof value.actorId === 'string' && typeof value.callId === 'string' && typeof value.handoffId === 'string'
      ? value : null;
  } catch { return null; }
}

function writeTabSupport(value: TabSupport | null) {
  try {
    if (value) sessionStorage.setItem(supportKey, JSON.stringify(value));
    else sessionStorage.removeItem(supportKey);
  } catch { /* Storage can be blocked. In-memory recovery still works. */ }
}

export function PendingProvider({ children, actorId, clearStoredSupport, bookingRecovery, rememberBooking, forgetBooking }: {
  children: ReactNode; actorId?: string; clearStoredSupport?: boolean;
  bookingRecovery?: BookingRecovery;
  rememberBooking: (recovery: BookingRecovery) => void; forgetBooking: (actorId: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [restored] = useState(() => {
    const value = readTabSupport();
    return value?.actorId === actorId ? value : null;
  });
  const [activeCalls, setActiveCalls] = useState<Record<string, string>>(() => restored ? { [restored.actorId]: restored.callId } : {});
  const [activeHandoffs, setActiveHandoffs] = useState<Record<string, string>>(() => restored ? { [restored.actorId]: restored.handoffId } : {});
  const mounted = useRef(false);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    const value = readTabSupport();
    if (clearStoredSupport || (actorId && value && value.actorId !== actorId)) writeTabSupport(null);
  }, [actorId, clearStoredSupport]);
  const rememberCall = useCallback((owner: string, callId: string | null) => {
    if (mounted.current && owner === actorId) {
      const value = readTabSupport();
      if (value?.actorId === owner && value.callId !== callId) writeTabSupport(null);
    }
    setActiveCalls((previous) => {
      const updated = { ...previous }; if (callId) updated[owner] = callId; else delete updated[owner]; return updated;
    });
  }, [actorId]);
  const rememberHandoff = useCallback((owner: string, handoffId: string | null, callId?: string) => {
    if (mounted.current && owner === actorId) {
      if (handoffId && callId) writeTabSupport({ actorId: owner, callId, handoffId });
      else if (!handoffId) writeTabSupport(null);
    }
    setActiveHandoffs((previous) => {
      const updated = { ...previous }; if (handoffId) updated[owner] = handoffId; else delete updated[owner]; return updated;
    });
  }, [actorId]);
  const value = useMemo(() => ({ pending, setPending, bookingRecovery, rememberBooking, forgetBooking,
    activeCalls, activeHandoffs, rememberCall, rememberHandoff }), [pending, bookingRecovery, rememberBooking, forgetBooking, activeCalls, activeHandoffs, rememberCall, rememberHandoff]);
  return <PendingContext.Provider value={value}>{children}</PendingContext.Provider>;
}

export function usePendingStatus(): PendingContextValue | null { return useContext(PendingContext); }
