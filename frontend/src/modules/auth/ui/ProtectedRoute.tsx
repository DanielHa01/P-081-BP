import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../model/useAuth';
import { canAccessRole } from '../model/permissions';
import type { Role } from '../model/roles';

export function ProtectedRoute({ roles }: { roles: readonly Role[] }) {
  const { status, session } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <p role="status" className="page-loading">Đang kiểm tra phiên đăng nhập…</p>;
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (!canAccessRole(session, roles)) return <Navigate to="/forbidden" replace />;
  return <Outlet />;
}
