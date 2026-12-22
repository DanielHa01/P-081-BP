import { createPortal } from 'react-dom';
import { useId, useLayoutEffect, useRef, type ReactNode } from 'react';
import './surface-dialog.css';

export function ReconciliationDialog({ title, description, children, onDismiss, returnFocus, presentation }: {
  title: string; description?: string; children: ReactNode; onDismiss?: () => void; returnFocus?: () => HTMLElement | null;
  presentation?: { className: string; headerClassName: string; copyClassName: string; actionsClassName: string; icon: ReactNode; trailing?: ReactNode };
}) {
  const label = useId();
  const descriptionId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const element = dialog.current;
    const previous = document.activeElement;
    element?.showModal();
    element?.querySelector<HTMLButtonElement>('button:not(:disabled)')?.focus({ preventScroll: true });
    return () => {
      element?.close();
      if (previous instanceof HTMLElement && previous !== document.body && previous.isConnected && !previous.closest('[hidden]')) {
        previous.focus({ preventScroll: true });
      } else {
        queueMicrotask(() => returnFocus?.()?.focus({ preventScroll: true }));
      }
    };
  }, [returnFocus]);
  return createPortal(<dialog ref={dialog} className={presentation?.className ?? 'call-recovery-dialog movie-warning-dialog'} aria-labelledby={label} aria-describedby={description ? descriptionId : undefined}
    onCancel={(event) => { event.preventDefault(); onDismiss?.(); }}
    onKeyDown={(event) => {
      if (event.key !== 'Tab') return;
      const actions = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
        'button:not(:disabled), a[href], input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]',
      )).filter((item) => !item.closest('[hidden]') && item.tabIndex >= 0);
      const first = actions[0], last = actions[actions.length - 1];
      if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
        event.preventDefault();
        (event.shiftKey ? last : first)?.focus({ preventScroll: true });
      }
    }}>
    {presentation ? <div className={presentation.headerClassName}>
      {presentation.icon}
      <div className={presentation.copyClassName}><h2 id={label}>{title}</h2>{description && <p id={descriptionId} role="status">{description}</p>}</div>
      {presentation.trailing}
    </div> : <><h2 id={label}>{title}</h2>{description && <p id={descriptionId} role="status">{description}</p>}</>}
    <div className={presentation?.actionsClassName ?? 'call-recovery-actions'}>{children}</div>
  </dialog>, document.body);
}
