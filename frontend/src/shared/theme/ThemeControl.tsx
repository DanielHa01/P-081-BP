import { useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { useTheme } from './ThemeProvider';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';

export function ThemeSwitch() {
  const { resolvedTheme, setPreference } = useTheme();
  return <div className="theme-switch" role="group" aria-label="Giao diện">
    {(['light', 'dark'] as const).map((theme) => <button key={theme} type="button" aria-pressed={resolvedTheme === theme}
      onClick={(event) => {
        const { left, top, width, height } = event.currentTarget.getBoundingClientRect();
        setPreference(theme, { x: left + width / 2, y: top + height / 2 });
      }}><DesktopIcon name={theme === 'light' ? 'sun' : 'moon'} size={16} />{theme === 'light' ? 'Sáng' : 'Tối'}</button>)}
  </div>;
}

export function ThemeControl() {
  const { preference, setPreference } = useTheme();
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const choices = [{ value: 'light', icon: '☀', label: 'Sáng' }, { value: 'dark', icon: '☾', label: 'Tối' }, { value: 'system', icon: '◐', label: 'Theo hệ thống' }] as const;
  return <div className="theme-control" onKeyDown={(event) => { if (event.key === 'Escape' && open) { setOpen(false); trigger.current?.focus(); } }} onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}>
    <button ref={trigger} type="button" className="theme-trigger" aria-label="Giao diện" aria-expanded={open} aria-controls="theme-options" onClick={() => setOpen(!open)}>◐ <span>Giao diện</span></button>
    {open && <div id="theme-options" className="theme-options" role="group" aria-label="Chọn giao diện">{choices.map((choice) => <button type="button" key={choice.value} aria-pressed={preference === choice.value} onClick={(event) => { const rect = event.currentTarget.getBoundingClientRect(); const origin = event.detail === 0 ? { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 } : { x: event.clientX, y: event.clientY }; flushSync(() => setOpen(false)); trigger.current?.focus({ preventScroll: true }); setPreference(choice.value, origin); }}><span aria-hidden="true">{choice.icon}</span> {choice.label} {preference === choice.value && <span aria-hidden="true">✓</span>}</button>)}</div>}
  </div>;
}
