import { LoginCityMap } from './LoginCityMap';
import { TopographicContours } from '@/shared/ui/TopographicContours';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { HeaderBrand } from '@/shared/ui/HeaderBrand';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { panelMotion, promoMotion } from '@/shared/motion/movie-motion';
import { useFeedback } from '@/shared/ui/feedback/feedback-context';
import { canAccessRole, homeForSession, PhoneOtpForm, useAuth, type AuthSession, type Role } from '@/modules/auth';
import { ThemeSwitch } from '@/shared/theme/ThemeControl';
import { PetMascot } from '@/shared/assets/PetMascot';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import './auth-screen.css';

export function LoginPage() {
  const { error, session } = useAuth();
  const publishFeedback = useFeedback();
  const navigate = useNavigate();
  const location = useLocation();
  const [help, setHelp] = useState(false);
  const reduced = useReducedMotion();
  function routeForSession(authenticated: AuthSession) {
    const requested: unknown = location.state?.from;
    if (typeof requested === 'string' && /^\/(customer|operator)\//.test(requested) && !requested.includes('\\')) {
      const role = requested.split('/')[1] as Role;
      if (canAccessRole(authenticated, [role])) return requested;
    }
    return homeForSession(authenticated);
  }
  function showDesktopFeedback(message: string) {
    if (!window.matchMedia('(min-width: 961px)').matches) return false;
    publishFeedback(message);
    return true;
  }
  async function finishLogin(authenticated: AuthSession) {
    const target = routeForSession(authenticated);
    if (!window.matchMedia('(min-width: 961px)').matches) {
      await navigate(target, { replace: true, state: { justSignedIn: true } });
      return;
    }
    await navigate(target, { replace: true });
    publishFeedback('Đăng nhập thành công');
  }
  return <main className="auth-desktop product-auth">
    <header className="product-topbar"><div className="auth-header-inner">
      <Link to="/login" className="product-brand"><HeaderBrand /></Link>
      <span className="auth-service-badge"><i aria-hidden="true" />Tổng đài AI 24/7 sẵn sàng hỗ trợ đặt xe</span>
      <ThemeSwitch />
      <button className="button button-secondary" aria-expanded={help} onClick={() => setHelp(!help)}><DesktopIcon name="headset" /> Cần trợ giúp?</button>
    </div></header>
    <div className="login-landscape">
      <LoginCityMap />
      <TopographicContours />
      <AnimatePresence initial={false} mode="wait">
        {help && <motion.p key="login-help" className="notice auth-help movie-motion" {...(!reduced && promoMotion)}>
          Kiểm tra địa chỉ email và thư rác nếu chưa thấy mã. Hãy dùng mã mới nhất và đợi hết thời gian chờ để gửi lại.
        </motion.p>}
      </AnimatePresence>
      <p className="auth-passwordless-badge">Đăng nhập nhanh không cần mật khẩu · Bảo mật 2 lớp OTP</p>
      <div className="auth-desktop-grid">
        <motion.section {...(reduced ? {} : panelMotion)} className="login-card" aria-label="Đăng nhập">
          <PhoneOtpForm onCodeSent={showDesktopFeedback} onAuthenticated={(authenticated) => { void finishLogin(authenticated); }} />
          {error && <p role="alert" className="error-message">{error}</p>}
          {session && <Link className="button button-secondary auth-session-back" to={routeForSession(session)}>← Quay lại</Link>}
        </motion.section>
        <motion.aside {...(reduced ? {} : promoMotion)} className="auth-intro urban-map-surface">
          <UrbanMapArtwork hero />
          <div className="auth-intro-top">
            <div className="auth-value-heading"><small>AI VOICE MOBILITY · GSM-08</small>
              <h2>GSM-08</h2><p>Trợ lý đặt xe thông minh – Dễ dùng cho mọi lứa tuổi</p>
              <div className="auth-accent" aria-hidden="true"><i /><i /><i /></div>
            </div>
            <div className="auth-pet-badge"><PetMascot size={62} mood="quoting" /><small>TRỢ LÝ AI</small><strong>Bé Xanh</strong></div>
          </div>
          <div className="auth-intro-details">
            <ul>
              <li><span className="feature-tile" aria-hidden="true"><DesktopIcon name="mic" /></span><div><strong>Đặt xe bằng giọng nói tự nhiên</strong><small>Nói điểm đón và điểm đến để lên hành trình khi thoại sẵn sàng.</small></div></li>
              <li><span className="feature-tile" aria-hidden="true"><DesktopIcon name="shield" /></span><div><strong>Báo giá minh bạch</strong><small>Xem cước theo từng loại xe trước khi đồng ý đặt.</small></div></li>
              <li><span className="feature-tile" aria-hidden="true"><DesktopIcon name="call" /></span><div><strong>Kết nối tổng đài viên</strong><small>Gửi yêu cầu hỗ trợ trực tiếp trong phiên đặt xe.</small></div></li>
            </ul>
            <blockquote>“Một câu nói – Hành trình trọn vẹn.”</blockquote>
          </div>
        </motion.aside>
      </div>
      <footer className="auth-legal">Thông tin nhận mã được dùng để xác minh tài khoản GSM-08.</footer>
    </div>
    <footer className="auth-legal">Thông tin nhận mã được dùng để xác minh tài khoản GSM-08. <Link to="/privacy">Chính sách dữ liệu</Link></footer>
  </main>;
}
