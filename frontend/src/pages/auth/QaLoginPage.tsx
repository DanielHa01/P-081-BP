import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { HeaderBrand } from '@/shared/ui/HeaderBrand';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useEffect, useState, type FormEvent } from 'react';
import { canAccessRole, homeForRole, homeForSession, useAuth, type AuthSession, type Role } from '@/modules/auth';
import { ThemeControl } from '@/shared/theme/ThemeControl';
import { PetMascot } from '@/shared/assets/PetMascot';
import { env } from '@/shared/config';

export function QaLoginPage() {
  const { demo, status, error, session, signInDemo, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  useEffect(() => { document.title = "GSM-08 · QA"; return () => { document.title = "GSM-08"; }; }, []);
  function routeForSession(authenticated: AuthSession) {
    const requested: unknown = location.state?.from;
    if (typeof requested === 'string' && /^\/(customer|operator)\//.test(requested) && !requested.includes('\\')) {
      const role = requested.split('/')[1] as Role;
      if (canAccessRole(authenticated, [role])) return requested;
    }
    return homeForSession(authenticated);
  }
  async function login(event: FormEvent) {
    event.preventDefault();
    try {
      const authenticated = await signIn(email, password);
      if (authenticated) navigate(routeForSession(authenticated), { replace: true });
    } catch { /* Provider displays a neutral error. */ }
    setPassword('');
  }
  function openDemo(role: Role) {
    signInDemo(role);
    navigate(homeForRole(role));
  }
  return <main className="auth-desktop">
    <header className="product-topbar qa-login-topbar">
      <Link to="/dev/login" className="product-brand"><HeaderBrand /></Link>
      <ThemeControl />
      {!env.humanRelayQa && <Link className="button button-secondary" to="/login">Đăng nhập OTP</Link>}
    </header>
    <div className="auth-desktop-grid">
    <section className="login-card" aria-label="Đăng nhập">
      {demo ? <>
        <h1>Khám phá hai góc nhìn</h1>
        <p>Chọn vai trò để xem giao diện mẫu. Đây là phiên mô phỏng trong trình duyệt, không phải tài khoản thật.</p>
        <button className="role-card" type="button" onClick={() => openDemo('customer')}>
          <span className="role-icon" aria-hidden="true">◉</span>
          <span><strong>Tôi là khách hàng</strong><small>Trải nghiệm màn hình gọi và thông tin chuyến</small></span><span aria-hidden="true">↗</span>
        </button>
        <button className="role-card" type="button" onClick={() => openDemo('operator')}>
          <span className="role-icon" aria-hidden="true">▤</span>
          <span><strong>Tôi là tổng đài viên</strong><small>Xem hàng chờ và không gian hỗ trợ</small></span><span aria-hidden="true">↗</span>
        </button>
        <div className="notice"><strong>Chế độ phát triển</strong><p>Chưa gọi xe, chưa kết nối tổng đài, không cần nhập thông tin cá nhân.</p></div>
      </> : <h1>Đăng nhập kiểm thử</h1>}
      {error && <p role="alert" className="error-message">{error}</p>}
      {session && <Link className="text-link" to={routeForSession(session)}>Tiếp tục phiên hiện tại →</Link>}
    </section>
    <section className="auth-intro urban-map-surface">
      <UrbanMapArtwork />
      <PetMascot size={120} />
      <h2>GSM-08</h2>
      <p>{env.humanRelayQa ? 'Kiểm thử cuộc gọi với tổng đài viên' : 'Trợ lý đặt xe thông minh'}</p>
      {!env.humanRelayQa && <ul>
        <li><strong>Đặt xe bằng giọng nói</strong><small>Trao đổi với trợ lý về điểm đón và điểm đến.</small></li>
        <li><strong>Nhập địa chỉ nhanh</strong><small>Kiểm tra hành trình, loại xe và giá trước khi xác nhận.</small></li>
        <li><strong>Hỗ trợ từ tổng đài viên</strong><small>Yêu cầu nhân viên tiếp nhận khi cần.</small></li>
      </ul>}
    </section>
    </div>
    {!demo && import.meta.env.DEV && <section className="seed-login" aria-label="Tài khoản phát triển">
        <h2>Tài khoản phát triển</h2>
        <form className="stack" onSubmit={(event) => { void login(event); }}>
          <label htmlFor="login-email">Email</label>
          <input id="login-email" type="email" autoComplete="username" required maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} />
          <label htmlFor="login-password">Mật khẩu</label>
          <input id="login-password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" required minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} />
          <button className="button button-secondary" type="button" aria-pressed={showPassword} onClick={() => setShowPassword(!showPassword)}>{showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}</button>
          <button type="submit" className="button button-primary" disabled={status === 'loading'}>{status === 'loading' ? 'Đang đăng nhập…' : 'Đăng nhập'}</button>
        </form>
    </section>}
  </main>;
}
