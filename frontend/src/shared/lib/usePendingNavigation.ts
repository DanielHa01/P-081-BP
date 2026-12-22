import { useEffect } from 'react';
import { useBlocker } from 'react-router-dom';
import { usePendingStatus } from './PendingProvider';

/** Keep an unresolved mutation on screen so its key can be reconciled. */
export function usePendingNavigation(pending: boolean, shouldBlock?: () => boolean) {
  const blocker = useBlocker(shouldBlock ?? pending);
  const setGlobalPending = usePendingStatus()?.setPending;
  useEffect(() => {
    setGlobalPending?.(pending);
    return () => { setGlobalPending?.(false); };
  }, [pending, setGlobalPending]);
  useEffect(() => {
    if (!pending) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [pending]);
  return blocker;
}
