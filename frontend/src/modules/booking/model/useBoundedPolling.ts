import { useEffect, useRef, useState } from 'react';

/** Each operation owns its own bounded read budget; a changed owner cancels old timers. */
export function useBoundedPolling(owner: string | null, paused: boolean, poll: (isCurrent: () => boolean) => Promise<void>, limit = 20, intervalMs = 4000) {
  const budget = useRef({ owner: null as string | null, count: 0 });
  const generation = useRef(0);
  const latestPoll = useRef(poll);
  const [exhaustedOwner, setExhaustedOwner] = useState<string | null>(null);
  useEffect(() => { latestPoll.current = poll; }, [poll]);
  useEffect(() => { generation.current += 1; return () => { generation.current += 1; }; }, [owner]);
  useEffect(() => {
    const token = generation.current;
    if (budget.current.owner !== owner) { budget.current = { owner, count: 0 }; setExhaustedOwner(null); }
    if (!owner || paused) return;
    if (budget.current.count >= limit) {
      setExhaustedOwner(owner);
      return;
    }
    let active = true;
    let timer: number;
    function schedule() {
      timer = window.setTimeout(() => {
        budget.current.count += 1;
        void latestPoll.current(() => generation.current === token).finally(() => {
          if (!active || generation.current !== token) return;
          if (budget.current.count >= limit) setExhaustedOwner(owner);
          else schedule();
        });
      }, intervalMs);
    }
    schedule();
    return () => { active = false; window.clearTimeout(timer); };
  }, [owner, paused, limit, intervalMs]);
  return owner !== null && owner === exhaustedOwner;
}
