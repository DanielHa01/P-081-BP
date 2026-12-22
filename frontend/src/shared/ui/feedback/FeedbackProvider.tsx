import { useCallback, useEffect, useRef, type CSSProperties, type ReactNode } from 'react';
import { cssTransition, ToastContainer, toast, type Id } from 'react-toastify';
import { useTheme } from '@/shared/theme/ThemeProvider';
import { DesktopIcon } from '../DesktopIcon';
import { FeedbackContext } from './feedback-context';
import 'react-toastify/dist/ReactToastify.css';
import './feedback.css';

const reveal = cssTransition({ enter: 'feedback-in', exit: 'feedback-out', collapse: false });
const containerId = 'login-feedback';
const autoClose = 4000;
const feedbackStyle = { '--login-feedback-duration': `${autoClose}ms` } as CSSProperties;
const headerSelector = 'header.product-topbar, aside.sidebar';

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const { resolvedTheme } = useTheme();
  const host = useRef<HTMLDivElement>(null);
  const currentToast = useRef<Id | null>(null);
  const positionBelowHeader = useCallback(() => {
    const header = document.querySelector(headerSelector);
    if (header) host.current?.style.setProperty('--login-feedback-header-bottom', `${header.getBoundingClientRect().bottom}px`);
  }, []);

  const publish = useCallback((message: string) => {
    positionBelowHeader();
    toast.clearWaitingQueue({ containerId });
    if (currentToast.current !== null) toast.dismiss({ id: currentToast.current, containerId });
    currentToast.current = toast.success(message, { containerId });
  }, [positionBelowHeader]);

  useEffect(() => {
    let header: Element | null = null;
    const resize = new ResizeObserver(positionBelowHeader);
    const followHeader = () => {
      const nextHeader = document.querySelector(headerSelector);
      if (nextHeader === header) return;
      resize.disconnect();
      header = nextHeader;
      if (header) resize.observe(header);
      positionBelowHeader();
    };
    // Auth transitions can replace the header after the toast was published.
    const routeChanges = new MutationObserver(followHeader);
    routeChanges.observe(document.getElementById('root') ?? document.body, { childList: true, subtree: true });
    followHeader();
    window.addEventListener('resize', positionBelowHeader);
    return () => {
      routeChanges.disconnect();
      resize.disconnect();
      window.removeEventListener('resize', positionBelowHeader);
    };
  }, [positionBelowHeader]);

  return <FeedbackContext.Provider value={publish}>
    {children}
    <div ref={host} className="login-feedback-host" role="status" aria-atomic="true" style={feedbackStyle}>
      <ToastContainer containerId={containerId} position="top-center" theme={resolvedTheme} role="presentation" transition={reveal} icon={<DesktopIcon name="check" size={18} />}
        autoClose={autoClose} limit={1} closeButton={false} closeOnClick={false}
        draggable={false} pauseOnHover={false} pauseOnFocusLoss={false} />
    </div>
  </FeedbackContext.Provider>;
}
