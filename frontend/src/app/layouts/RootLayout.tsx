import { Outlet } from 'react-router-dom';
import { env } from '@/shared/config';
import { useSyncExternalStore } from 'react';

function subscribeNetwork(callback: () => void) {
  window.addEventListener('online', callback);
  window.addEventListener('offline', callback);
  return () => { window.removeEventListener('online', callback); window.removeEventListener('offline', callback); };
}

export function RootLayout() {
  const online = useSyncExternalStore(subscribeNetwork, () => navigator.onLine, () => true);
  return <>
    {env.qaControls && <div className="demo-banner" role="status">
      <span className="demo-dot" aria-hidden="true" />
      <strong>GIAO DIỆN MẪU</strong><span>— chưa kết nối dịch vụ</span>
    </div>}
    {!online && <p className="notice notice-warning offline-banner" role="status">Bạn đang ngoại tuyến. Khi có mạng trở lại, hãy kiểm tra trạng thái yêu cầu trước khi gửi lại.</p>}
    <Outlet />
    {env.qaControls && <aside id="qa-tools" aria-label="Công cụ kiểm thử phát triển" />}
  </>;
}
