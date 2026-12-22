import { act, renderHook } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { ThemeProvider, useTheme } from './ThemeProvider';

afterEach(() => { vi.unstubAllGlobals(); localStorage.removeItem('gsm08.theme'); });

it('updates system preference, respects manual choice and removes its listener', () => {
  let matches = false;
  let listener: (() => void) | undefined;
  const remove = vi.fn();
  vi.stubGlobal('matchMedia', () => ({ get matches() { return matches; }, addEventListener: (_: string, callback: () => void) => { listener = callback; }, removeEventListener: remove }));
  const { result, unmount } = renderHook(() => useTheme(), { wrapper: ThemeProvider });
  expect(result.current.resolvedTheme).toBe('light');
  matches = true; act(() => listener?.());
  expect(result.current.resolvedTheme).toBe('dark');
  act(() => result.current.setPreference('light'));
  matches = false; act(() => listener?.());
  matches = true; act(() => listener?.());
  expect(result.current.resolvedTheme).toBe('light');
  unmount();
  expect(remove).toHaveBeenCalledWith('change', listener);
});
