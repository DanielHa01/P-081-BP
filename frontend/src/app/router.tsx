import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { createBrowserRouter, Navigate, useRouteError } from 'react-router-dom';
import { ProtectedRoute, homeForSession, useAuth } from '@/modules/auth';
import { env } from '@/shared/config';
import { RootLayout } from './layouts/RootLayout';
import { WorkspaceLayout } from './layouts/WorkspaceLayout';

function EntryRedirect() {
  const { session, status } = useAuth();
  if (status === 'loading') return <p role="status" className="page-loading">Đang kiểm tra phiên đăng nhập…</p>;
  return <Navigate to={homeForSession(session)} replace />;
}

function RouteError() {
  useRouteError(); // Do not expose transport errors, stack traces or credentials to the page.
  return <main className="system-page urban-map-surface"><UrbanMapArtwork surface="neutral" /><span className="eyebrow">KHÔNG THỂ HIỂN THỊ</span><h1>Workspace cần được tải lại</h1><p>Vui lòng tải lại trang. Nếu lỗi tiếp tục, liên hệ nhóm phát triển.</p><a className="button button-primary" href="/">Tải lại workspace</a></main>;
}

export const router = createBrowserRouter([{
  element: <RootLayout />, errorElement: <RouteError />,
  children: [
    { index: true, element: <EntryRedirect /> },
    { path: '/login', lazy: async () => ({ Component: (await import('@/pages/auth/LoginPage')).LoginPage }) },
    ...(import.meta.env.DEV ? [{ path: '/dev/login', lazy: async () => ({ Component: (await import('@/pages/auth/QaLoginPage')).QaLoginPage }) }] : []),
    { path: '/privacy', lazy: async () => ({ Component: (await import('@/pages/system/PrivacyPage')).PrivacyPage }) },
    { path: '/forbidden', lazy: async () => ({ Component: (await import('@/pages/system/ForbiddenPage')).ForbiddenPage }) },
    { element: <ProtectedRoute roles={['customer']} />, children: [{
      element: <WorkspaceLayout role="customer" />, children: [
        ...(import.meta.env.DEV && env.liveKitQa
          ? [{ path: '/dev/livekit', lazy: async () => ({ Component: (await import('@/pages/customer/LiveKitQaPage')).LiveKitQaPage }) }]
          : []),
        { path: '/customer', element: <Navigate to="/customer/call" replace /> },
        { path: '/customer/call', lazy: async () => ({ Component: (await import('@/pages/customer/CallPage')).CallPage }) },
        { path: '/customer/trips', lazy: async () => ({ Component: (await import('@/pages/customer/TripPage')).TripPage }) },
      ],
    }] },
    { element: <ProtectedRoute roles={['operator']} />, children: [{
      element: <WorkspaceLayout role="operator" />, children: [
        { path: '/operator', element: <Navigate to="/operator/queue" replace /> },
        { path: '/operator/queue', lazy: async () => ({ Component: (await import('@/pages/operator/QueuePage')).QueuePage }) },
        { path: '/operator/calls/:callId', lazy: async () => ({ Component: (await import('@/pages/operator/CallWorkspacePage')).CallWorkspacePage }) },
      ],
    }] },
    { path: '*', lazy: async () => ({ Component: (await import('@/pages/system/NotFoundPage')).NotFoundPage }) },
  ],
}]);
