import { createPortal } from 'react-dom';
import type { ReactNode } from 'react';
import { env } from '@/shared/config';

export function QaTools({ children }: { children: ReactNode }) {
  if (!env.qaControls) return null;
  const target = document.getElementById('qa-tools');
  return target ? createPortal(children, target) : null;
}
