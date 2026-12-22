import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return <main className="system-page urban-map-surface"><UrbanMapArtwork surface="neutral" /><span className="system-code">404</span><h1>Trang này chưa có trong hành trình</h1><p>Kiểm tra lại đường dẫn hoặc trở về workspace.</p><Link className="button button-primary" to="/">Về trang bắt đầu</Link></main>;
}
