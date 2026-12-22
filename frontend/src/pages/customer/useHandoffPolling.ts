import { useEffect, useEffectEvent } from 'react';

/** Poll only while the customer can see the call. Recheck promptly when they return. */
export function useHandoffPolling(owner: string | null, paused: boolean, claimed: boolean, refresh: (isCurrent: () => boolean) => Promise<void>) {
  const read = useEffectEvent(refresh);
  useEffect(() => {
    if (!owner || paused) return;
    let active = true;
    let running = false;
    let timer: number | undefined;
    let attempt = 0;
    const canRead = () => active && navigator.onLine && !document.hidden;

    function schedule() {
      if (!canRead()) return;
      timer = window.setTimeout(run, claimed ? 3_000 : Math.min(30_000, 5_000 * 2 ** Math.floor(attempt / 3)));
    }
    function run() {
      window.clearTimeout(timer);
      if (!canRead() || running) return;
      running = true;
      attempt += 1;
      void read(() => active).finally(() => {
        running = false;
        schedule();
      });
    }
    function wake() {
      window.clearTimeout(timer);
      attempt = 0;
      run();
    }

    schedule();
    window.addEventListener('online', wake);
    window.addEventListener('focus', wake);
    window.addEventListener('offline', wake);
    document.addEventListener('visibilitychange', wake);
    return () => {
      active = false;
      window.clearTimeout(timer);
      window.removeEventListener('online', wake);
      window.removeEventListener('focus', wake);
      window.removeEventListener('offline', wake);
      document.removeEventListener('visibilitychange', wake);
    };
  }, [owner, paused, claimed]);
}
