import { useEffect, useState } from 'react';
import { DesktopIcon } from './DesktopIcon';

export function HeaderAccountAvatar({ url }: { url?: string }) {
  const [ready, setReady] = useState('');
  useEffect(() => {
    if (!url) return;
    const image = new Image();
    image.referrerPolicy = 'no-referrer';
    image.onload = () => setReady(url);
    image.onerror = () => setReady('');
    image.src = url;
    return () => { image.onload = image.onerror = null; };
  }, [url]);
  return <span aria-hidden="true" className="header-account-avatar">
    {url && ready ? <img src={ready} alt="" referrerPolicy="no-referrer" onError={() => setReady('')} />
      : <DesktopIcon name="settings" size={22} />}
  </span>;
}

export function AccountAvatar({ url, name = '', compact = false }: { url?: string; name?: string; compact?: boolean }) {
  const [failed, setFailed] = useState<string>();
  if (compact && (!url || url === failed)) return <DesktopIcon name="settings" size={18} />;
  const words = name.trim().split(/\s+/);
  const initials = (words.length === 1 ? words : [words[0], words[words.length - 1]])
    .map((word) => Array.from(word)[0]).join('').toLocaleUpperCase('vi');
  return <span aria-hidden="true" className={`${compact ? 'gsm:size-6' : 'gsm:size-16'} gsm:inline-grid gsm:shrink-0 gsm:place-items-center gsm:overflow-hidden gsm:rounded-full gsm:bg-[var(--green-soft)] gsm:text-[var(--green-dark)]`}>
    {url && url !== failed
      ? <img src={url} alt="" referrerPolicy="no-referrer" className="gsm:block gsm:size-full gsm:object-cover" onError={() => setFailed(url)} />
      : initials ? <span className="gsm:text-xl gsm:font-bold">{initials}</span> : <DesktopIcon name="user" size={28} />}
  </span>;
}
