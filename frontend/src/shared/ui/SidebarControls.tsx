import { useId, useLayoutEffect, useRef, useState, useSyncExternalStore, type ComponentProps, type ReactNode } from 'react';
import { DesktopIcon } from './DesktopIcon';
import './sidebar-controls.css';

/** Presentation only. Keep the existing rail children and their owners mounted. */
export function SidebarControls({ label, icon, identity, voiceStatus, minWidth = 961, panelId, side = 'start' }: {
  label: string; icon: ComponentProps<typeof DesktopIcon>['name']; identity?: ReactNode; voiceStatus?: string;
  minWidth?: number; panelId?: string; side?: 'start' | 'end';
}) {
  const id = useId();
  const controls = useRef<HTMLDivElement>(null);
  const query = `(min-width: ${minWidth}px)`;
  const desktop = useSyncExternalStore(listener => {
    const viewport = window.matchMedia?.(query);
    viewport?.addEventListener?.('change', listener);
    return () => viewport?.removeEventListener?.('change', listener);
  }, () => window.matchMedia?.(query).matches ?? false, () => false);
  const [collapsed, setCollapsed] = useState(false);
  const compact = desktop && collapsed;
  useLayoutEffect(() => {
    const toolbar = controls.current;
    const panel = toolbar?.parentElement;
    if (!panel || !toolbar || panelId) return;
    const originalId = panel.id;
    if (!originalId) panel.id = id;
    return () => { if (!originalId) panel.removeAttribute('id'); };
  }, [id, panelId]);
  useLayoutEffect(() => {
    const toolbar = controls.current;
    const panel = toolbar?.parentElement;
    if (!compact || !panel || !toolbar) return;
    const owned = new Set<HTMLElement>();
    const conceal = () => {
      for (const child of panel.children) {
        if (child instanceof HTMLElement && child !== toolbar && !child.inert && !child.matches('.urban-map-art')) {
          child.inert = true;
          owned.add(child);
        }
      }
    };
    conceal();
    const observer = new MutationObserver(conceal);
    observer.observe(panel, { childList: true });
    return () => {
      observer.disconnect();
      for (const child of owned) child.inert = false;
    };
  }, [compact]);
  const action = `${compact ? 'Mở rộng' : 'Thu gọn'} ${label}`;
  return <div ref={controls} className="floating-sidebar-controls" hidden={!desktop} data-collapsed={compact} data-sidebar-side={side}>
    <button type="button" className="floating-sidebar-toggle gsm:grid gsm:size-11 gsm:place-items-center gsm:rounded-full"
      aria-expanded={!compact} aria-controls={panelId ?? id} aria-label={action} title={action}
      onClick={event => { event.currentTarget.focus({ preventScroll: true }); setCollapsed(value => !value); }}>
      <DesktopIcon name="chevron" size={20} />
    </button>
    {compact && <div className="floating-sidebar-icons gsm:grid gsm:justify-items-center gsm:gap-3">
      <span aria-hidden="true">{identity ?? <DesktopIcon name={icon} size={25} />}</span>
      {voiceStatus && <span className="floating-sidebar-state" role="status">
        {voiceStatus.startsWith('Mic ') && <DesktopIcon name={voiceStatus === 'Mic đang thu' ? 'mic' : 'micOff'} size={19} />}
        {voiceStatus}
      </span>}
    </div>}
  </div>;
}
