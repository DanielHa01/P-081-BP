import { motion, useReducedMotion } from 'framer-motion';
import { useCallback, useRef, useState } from 'react';
import { AccountProfileDialog } from '@/pages/account/AccountProfileDialog';
import { AccountAvatar, HeaderAccountAvatar } from '@/shared/ui/AccountAvatar';
import { HeaderBrand } from '@/shared/ui/HeaderBrand';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth, type Role } from '@/modules/auth';
import { getOperatorView, operatorNavigation, useSupportSession, voiceInvitation } from '@/modules/handoff';
import { usePendingStatus } from '@/shared/lib/PendingProvider';
import { ThemeControl, ThemeSwitch } from '@/shared/theme/ThemeControl';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { env } from '@/shared/config';

const CUSTOMER_NAVIGATION = [
  { to: '/customer/call', label: 'Gọi trợ lý' },
  { to: '/customer/trips', label: 'Chuyến của tôi' },
] as const;

export function WorkspaceLayout({ role }: { role: Role }) {
  const { session, demo, error, signOut } = useAuth();
  const [profileOpen, setProfileOpen] = useState(false);
  const account = useRef<HTMLElement>(null);
  const returnAccountFocus = useCallback(() => account.current, []);
  const { activeHandoff } = useSupportSession();
  const pending = usePendingStatus()?.pending ?? false;
  const navigate = useNavigate();
  const location = useLocation();
  const onOperatorCall = role === 'operator' && location.pathname.startsWith('/operator/calls/');
  const operatorView = operatorNavigation[onOperatorCall ? 'assigned' : getOperatorView(location.search)];
  const onCustomerCall = role === 'customer' && location.pathname === '/customer/call';
  const activeSupport = activeHandoff?.status === 'WAITING' || activeHandoff?.status === 'CLAIMED';
  const onSupport = onCustomerCall && activeSupport && location.state?.showCallHome !== true;
  const unreadSupport = voiceInvitation(activeHandoff)?.status === 'PENDING';
  const reducedMotion = useReducedMotion();
  const indicator = <motion.span aria-hidden="true" className="header-active-indicator"
    layoutId="header-active-indicator" transition={{ duration: reducedMotion ? 0 : 0.3, ease: 'easeOut' }} />;
  return <div className={`workspace desktop-workspace desktop-workspace-${role}`}>
    <a href="#main-content" className="skip-link">Đến nội dung chính</a>
    <aside className="sidebar" aria-label="Điều hướng chính">
      <NavLink to={role === 'customer' ? '/customer/call' : operatorNavigation.queue.to} className="brand"
        state={role === 'customer' ? { returnToCallHome: true } : undefined}
        replace={onCustomerCall}>
        <HeaderBrand operator={role === 'operator'} />
      </NavLink>
      <nav className="nav-list">
        {role === 'operator' ? <>
          {onOperatorCall && <Link to={operatorNavigation.queue.to} className="nav-item">{operatorNavigation.queue.label}</Link>}
          <span aria-current="page" className="nav-item active">{operatorView.label}{indicator}</span>
        </> : CUSTOMER_NAVIGATION.map((item) => <NavLink key={item.to} to={item.to}
          state={item.to === '/customer/call' && (onCustomerCall || activeSupport)
            ? activeSupport ? { showCallHome: true } : { returnToCallHome: true } : undefined}
          replace={onCustomerCall && item.to === '/customer/call'}
          aria-current={onSupport && item.to === '/customer/call' ? false : 'page'}
          className={({ isActive }) => `nav-item${isActive && !onSupport ? ' active' : ''}`}>
          {({ isActive }) => <>{item.label}{isActive && !onSupport && indicator}</>}
        </NavLink>)}
      </nav>
      {role === 'customer' && location.pathname === '/customer/call' && <div id="customer-call-header-actions" />}
      {role === 'customer' && location.pathname === '/customer/trips' && <div id="customer-call-header-actions">
        <Link className="button button-secondary call-support-button handoff-header-button" to="/customer/call"
          aria-label={unreadSupport ? 'Gặp nhân viên, 1 lời mời' : undefined} state={{ focusSupport: true, openSupportInvitation: unreadSupport }}>
          <DesktopIcon name="headset" size={20} /> Gặp nhân viên
          {unreadSupport && <span className="handoff-unread" aria-hidden="true">1</span>}
        </Link>
      </div>}
      <div className="account-block">
        <div className="avatar" aria-hidden="true">{session?.user.avatarUrl
          ? <AccountAvatar compact url={session.user.avatarUrl} /> : role === 'customer' ? 'KH' : 'NV'}</div>
        <div><strong>{session?.user.displayName}</strong><small>{demo ? 'Giao diện mẫu · Chưa kết nối dịch vụ' : 'Phiên đã xác thực'}</small></div>
      </div>
      {env.qaControls ? <ThemeControl /> : <ThemeSwitch />}
      <details className="account-menu movie-account-menu"
        onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false; }}
        onKeyDown={(event) => {
          if (event.key === 'Escape' && event.currentTarget.open) {
            event.currentTarget.open = false;
            event.currentTarget.querySelector('summary')?.focus();
          }
        }}>
        <summary ref={account} title={session?.user.displayName}><HeaderAccountAvatar key={session?.user.avatarUrl ? session.user.id : 'empty'} url={session?.user.avatarUrl} /> Tài khoản</summary>
        <div className="account-menu-panel">
          <button type="button" aria-haspopup="dialog" onClick={(event) => {
            const menu = event.currentTarget.closest('details');
            if (menu) menu.open = false;
            account.current?.focus({ preventScroll: true });
            setProfileOpen(true);
          }}><DesktopIcon name="user" size={17} /> Thông tin cá nhân</button>
          <button type="button" disabled={pending} onClick={() => { void signOut().then(() => { if (demo) navigate('/dev/login', { replace: true }); }); }}>
            <DesktopIcon name="logout" size={17} /> Đăng xuất
          </button>
        </div>
      </details>
    </aside>
    {profileOpen && session && <AccountProfileDialog key={session.user.id} session={session}
      onClose={() => setProfileOpen(false)} returnFocus={returnAccountFocus} />}
    <div className="workspace-body">
      <main id="main-content" className="main-content">
        {error && <div className="notice notice-warning" role="alert">{error}</div>}
        <Outlet />
      </main>
    </div>
  </div>;
}
