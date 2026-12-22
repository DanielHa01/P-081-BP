import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { flushSync } from 'react-dom';

type Preference = 'light' | 'dark' | 'system';
type Theme = 'light' | 'dark';
const key = 'gsm08.theme';
const transitionDurationMs = 750;
const valid = (value: string | null): value is Preference => value === 'light' || value === 'dark' || value === 'system';
function readPreference(): Preference {
  try { const value = localStorage.getItem(key); return valid(value) ? value : 'system'; } catch { return 'system'; }
}
function systemTheme(): Theme { return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'; }
type Origin = { x: number; y: number };
const ThemeContext = createContext<{ preference: Preference; resolvedTheme: Theme; setPreference: (value: Preference, origin?: Origin) => void } | null>(null);
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [preference, updatePreference] = useState<Preference>(readPreference);
  const [system, setSystem] = useState<Theme>(systemTheme);
  const active = useRef<ViewTransition | null>(null);
  const animation = useRef<Animation | null>(null);
  const generation = useRef(0);
  const fallbackTimer = useRef<number | undefined>(undefined);
  const cancel = useCallback(() => {
    generation.current += 1; active.current?.skipTransition(); active.current = null;
    animation.current?.cancel(); animation.current = null;
    window.clearTimeout(fallbackTimer.current); document.documentElement.classList.remove('theme-fallback', 'theme-reveal');
  }, []);
  const resolvedTheme = preference === 'system' ? system : preference;
  const setPreference = useCallback((value: Preference, origin?: Origin) => {
    cancel();
    const version = generation.current;
    const next = value === 'system' ? systemTheme() : value;
    const root = document.documentElement;
    const commit = () => {
      if (generation.current !== version) return;
      root.dataset.theme = next;
      flushSync(() => { updatePreference(value); setSystem(systemTheme()); });
      try { localStorage.setItem(key, value); } catch { /* In-memory preference remains usable. */ }
    };
    const changed = root.dataset.theme !== next;
    if (!changed || !origin || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { commit(); return; }
    if (!document.startViewTransition || !root.animate) {
      root.classList.add('theme-fallback'); commit();
      fallbackTimer.current = window.setTimeout(() => root.classList.remove('theme-fallback'), transitionDurationMs);
      return;
    }
    root.classList.add('theme-reveal');
    try {
      const transition = document.startViewTransition(commit); active.current = transition;
      void transition.ready.then(() => {
        if (generation.current !== version) return;
        const radius = Math.hypot(Math.max(origin.x, innerWidth - origin.x), Math.max(origin.y, innerHeight - origin.y));
        animation.current = root.animate({ clipPath: [`circle(0px at ${origin.x}px ${origin.y}px)`, `circle(${radius}px at ${origin.x}px ${origin.y}px)`] }, { duration: transitionDurationMs, easing: 'ease-in-out', pseudoElement: '::view-transition-new(root)' });
      }).catch(() => { if (generation.current === version) { root.classList.remove('theme-reveal'); commit(); } });
      void transition.finished.catch(() => undefined).finally(() => { if (generation.current === version) { root.classList.remove('theme-reveal'); active.current = null; } });
    } catch { root.classList.remove('theme-reveal'); commit(); }
  }, [cancel]);
  useEffect(() => {
    const media = window.matchMedia?.('(prefers-color-scheme: dark)');
    if (!media) return;
    const onChange = () => { cancel(); setSystem(media.matches ? 'dark' : 'light'); };
    media.addEventListener('change', onChange);
    onChange();
    return () => media.removeEventListener('change', onChange);
  }, [cancel]);
  useEffect(() => { document.documentElement.dataset.theme = resolvedTheme; }, [resolvedTheme]);
  useEffect(() => {
    const sync = (event: StorageEvent) => { if (event.key === key) { cancel(); updatePreference(valid(event.newValue) ? event.newValue : 'system'); } };
    window.addEventListener('storage', sync);
    return () => window.removeEventListener('storage', sync);
  }, [cancel]);
  useEffect(() => () => cancel(), [cancel]);
  return <ThemeContext.Provider value={{ preference, resolvedTheme, setPreference }}>{children}</ThemeContext.Provider>;
}
export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) throw new Error('ThemeProvider missing');
  return context;
}
