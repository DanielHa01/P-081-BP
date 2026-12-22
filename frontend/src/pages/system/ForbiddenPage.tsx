import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { Link } from 'react-router-dom';
import { homeForSession, useAuth } from '@/modules/auth';

export function ForbiddenPage() {
  const { session } = useAuth();
  return <main className="system-page urban-map-surface"><UrbanMapArtwork surface="neutral" /><span className="system-code">403</span><h1>Khu vực dành cho vai trò khác</h1><p>Phiên hiện tại không được mở giao diện này.</p><Link className="button button-primary" to={homeForSession(session)}>Về không gian của tôi</Link><Link className="text-link" to="/login">Về trang đăng nhập</Link></main>;
}
