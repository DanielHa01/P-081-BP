import type { TranscriptEntry } from "../model/types";
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { displayAddressMentions } from '@/shared/lib/address-display';
import './transcript-utilities.css';

const speakerLabels = { customer: "Khách hàng", agent: "AI", operator: "Tổng đài viên" };
const speakerIcons = { customer: 'user', agent: 'sparkle', operator: 'headset' } as const;

function TranscriptItem({ entry, seen, aiCall, latest }: { entry: TranscriptEntry; seen: Set<string>; aiCall: boolean; latest: boolean }) {
  const ref = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (seen.has(entry.id)) return;
    seen.add(entry.id);
    if (document.hidden || !window.matchMedia || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const animation = ref.current?.animate?.([{ opacity: .75, transform: 'translateY(4px)' }, { opacity: 1, transform: 'translateY(0)' }], { duration: 150, easing: 'ease-out' });
    return () => animation?.cancel();
  }, [entry.id, seen]);
  const latestStyle = aiCall && latest && entry.speaker !== 'operator'
    ? (entry.speaker === 'customer' ? 'gsm:pl-px' : 'gsm:border-l gsm:border-l-[var(--gsm-brand-teal)]') : undefined;
  return <li ref={ref} data-speaker={entry.speaker}><span className="transcript-avatar" aria-hidden="true"><DesktopIcon name={speakerIcons[entry.speaker]} size={17} /></span>
    <div className={latestStyle}><strong>{aiCall && entry.speaker === 'agent' ? 'Bé Xanh' : speakerLabels[entry.speaker]}</strong><p>{entry.speaker === 'agent' ? displayAddressMentions(entry.text) : entry.text}</p></div></li>;
}

export function TranscriptPanel({ entries, seen, badge, followLatest = false }: {
  entries: TranscriptEntry[]; seen?: Set<string>; badge?: string; followLatest?: boolean;
}) {
  const [localSeen] = useState(() => new Set<string>());
  const listRef = useRef<HTMLOListElement>(null);
  const atLatest = useRef(true);
  const listSize = useRef({ width: 0, height: 0 });
  const lastEntry = entries.at(-1)?.id;
  useLayoutEffect(() => {
    const list = listRef.current;
    if (followLatest && atLatest.current && list) list.scrollTop = list.scrollHeight;
  }, [followLatest, lastEntry]);
  useLayoutEffect(() => {
    const list = listRef.current;
    if (!followLatest || !list) return;
    const updateSize = () => {
      listSize.current = { width: list.clientWidth, height: list.clientHeight };
      if (atLatest.current) list.scrollTop = list.scrollHeight;
    };
    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(list);
    return () => observer.disconnect();
  }, [followLatest]);
  return (
    <section aria-label="Nội dung hội thoại" className="transcript-panel">
      <div className="transcript-title"><h3><DesktopIcon name="list" size={18} /> Nội dung cuộc trò chuyện</h3>{badge && <small>{badge}</small>}</div>
      {entries.length === 0 && <p className="muted">Nội dung sẽ xuất hiện khi phiên có sự kiện hội thoại.</p>}
      <ol ref={listRef} className={`transcript-list${followLatest ? ' gsm:min-h-0 gsm:overflow-y-auto' : ''}`} tabIndex={entries.length ? 0 : undefined} aria-label="Các lượt nói" aria-live="polite" aria-relevant="additions"
        onScroll={followLatest ? (event) => {
          const list = event.currentTarget;
          const { width, height } = listSize.current;
          if (list.clientWidth !== width || list.clientHeight !== height) return;
          atLatest.current = list.scrollHeight - list.clientHeight - list.scrollTop <= 16;
        } : undefined}>
        {entries.map((entry) => <TranscriptItem key={entry.id} entry={entry} seen={seen ?? localSeen} aiCall={followLatest} latest={entry.id === lastEntry} />)}
      </ol>
    </section>
  );
}
