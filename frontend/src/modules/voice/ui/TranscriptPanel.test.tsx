import { render } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { TranscriptPanel } from './TranscriptPanel';

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); delete (Element.prototype as Partial<Element>).animate; });

it('animates only new transcript entries, including after dock remount', () => {
  vi.stubGlobal('matchMedia', () => ({ matches: false }));
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  const animate = vi.fn(() => ({ cancel: vi.fn() }));
  Object.defineProperty(Element.prototype, 'animate', { configurable: true, writable: true, value: animate });
  const seen = new Set<string>();
  const first = { id: '1', speaker: 'agent' as const, text: 'Sample' };
  const second = { id: '2', speaker: 'customer' as const, text: 'Reply' };
  const panel = render(<TranscriptPanel seen={seen} entries={[first]} />);
  expect(animate).toHaveBeenCalledTimes(1);
  panel.rerender(<TranscriptPanel seen={seen} entries={[first, second]} />);
  expect(animate).toHaveBeenCalledTimes(2);
  panel.unmount();
  const reopened = render(<TranscriptPanel seen={seen} entries={[first, second]} />);
  expect(animate).toHaveBeenCalledTimes(2);
  reopened.unmount();
});
