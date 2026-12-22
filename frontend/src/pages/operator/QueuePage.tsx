import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion, useReducedMotion } from 'framer-motion';
import { panelMotion, buttonPressMotion } from '@/shared/motion/movie-motion';
import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { getOperatorView, operatorNavigation, queueReasons as reasons, useSupportGateway, type SupportObject } from '@/modules/handoff';
import { useAuth } from '@/modules/auth';
import { useRideGateway } from '@/modules/booking';
import { ApiError } from '@/shared/api';
import { usePendingNavigation } from '@/shared/lib/usePendingNavigation';
import { statusLabel } from '@/shared/ui/statusLabel';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import './queue-screen.css';
import '@/shared/styles/workspace-action-utilities.css';
import { OperatorAssignments } from './OperatorAssignments';
import { waitLabel } from './queue-time';

function clock(value: unknown) {
  return typeof value === 'string' && !Number.isNaN(Date.parse(value))
    ? new Date(value).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) : '';
}

export function QueuePage() {
  const { session } = useAuth();
  const gateway = useSupportGateway();
  const rides = useRideGateway();
  const navigate = useNavigate();
  const [items, setItems] = useState<SupportObject[]>([]);
  const [hasNewRequests, setHasNewRequests] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [cursor, setCursor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<{ id: string; key: string } | null>(null);
  const [canRetry, setCanRetry] = useState(false);
  const [filter, setFilter] = useState('');
  const [order, setOrder] = useState<'oldest' | 'newest'>('oldest');
  const view = getOperatorView(useLocation().search);
  const [now, setNow] = useState(() => Date.now());
  const [loadedAt, setLoadedAt] = useState('');
  const [resolvedCount, setResolvedCount] = useState<number | null>(null);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 15000);
    return () => window.clearInterval(timer);
  }, []);
  function markLoaded() {
    const time = Date.now();
    setNow(time); setLoadedAt(new Date(time).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }));
  }
  const lock = useRef(false);
  const claiming = useRef(false);
  const readVersion = useRef(0);
  const refreshing = useRef(false);
  const searchTimer = useRef<number | undefined>(undefined);
  const [claimingId, setClaimingId] = useState<string | null>(null);
  const [paginated, setPaginated] = useState(false);
  const blocking = useRef(false);
  const blocker = usePendingNavigation(!!claimingId || !!pending, () => claiming.current || blocking.current);
  function updatePending(value: { id: string; key: string } | null) { blocking.current = !!value; setPending(value); }
  async function refresh(automatic = false) {
    if (refreshing.current || (automatic && (searchTimer.current !== undefined || lock.current || blocking.current || paginated || document.hidden || !navigator.onLine))) return;
    refreshing.current = true;
    const version = ++readVersion.current;
    try {
      void gateway.today?.().then(summary => {
        if (version === readVersion.current) setResolvedCount(Number(summary.resolved_count));
      }).catch(() => { if (version === readVersion.current) setResolvedCount(null); });
      const result = await gateway.list(undefined, filter.trim());
      if (version !== readVersion.current) return;
      if (!Array.isArray(result.items)) throw new Error('Invalid queue');
      const next = result.items.filter((item): item is SupportObject => !!item && typeof item === 'object' &&
        typeof item.handoff_request_id === 'string' && item.status === 'WAITING');
      if (automatic) {
        const byId = new Map(next.map(item => [item.handoff_request_id, item]));
        const visible = new Set(items.map(item => item.handoff_request_id));
        setHasNewRequests(next.some(item => !visible.has(item.handoff_request_id)));
        setItems(items.flatMap(item => {
          const updated = byId.get(item.handoff_request_id);
          // The first page cannot establish the status of a row below its cursor.
          return updated ? [updated] : result.next_cursor ? [item] : [];
        }));
      } else {
        setHasNewRequests(false);
        setItems(next);
        setCursor(typeof result.next_cursor === 'string' ? result.next_cursor : null);
        setPaginated(false);
      }
      setError(''); markLoaded();
    } catch {
      if (!automatic && version === readVersion.current) setError('Không thể tải hàng chờ.');
    } finally {
      if (version === readVersion.current) {
        refreshing.current = false;
        setLoading(false);
      }
    }
  }
  const refreshQueue = useEffectEvent(refresh);
  useEffect(() => {
    searchTimer.current = window.setTimeout(() => {
      searchTimer.current = undefined;
      void refreshQueue();
    }, filter ? 250 : 0);
    const wake = () => { void refreshQueue(true); };
    const timer = window.setInterval(wake, 10000);
    document.addEventListener('visibilitychange', wake);
    window.addEventListener('focus', wake);
    window.addEventListener('online', wake);
    return () => {
      readVersion.current += 1;
      refreshing.current = false;
      window.clearTimeout(searchTimer.current);
      searchTimer.current = undefined;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', wake);
      window.removeEventListener('focus', wake);
      window.removeEventListener('online', wake);
    };
  }, [gateway, filter]);
  function openClaimed(id: string, ticket: SupportObject) {
    if (!session || ticket.handoff_request_id !== id || ticket.status !== 'CLAIMED' || ticket.operator_id !== session.user.id) return false;
    updatePending(null);
    claiming.current = false;
    navigate(`/operator/calls/${encodeURIComponent(id)}`);
    return true;
  }
  async function loadMore() {
    if (!cursor || lock.current || pending) return;
    lock.current = true; setBusy(true);
    const version = ++readVersion.current;
    refreshing.current = false;
    try {
      const result = await gateway.list(cursor, filter.trim());
      if (version !== readVersion.current) return;
      if (!Array.isArray(result.items)) throw new Error('Invalid queue');
      const next = result.items.filter((item): item is SupportObject => !!item && typeof item === 'object' && typeof item.handoff_request_id === 'string' && item.status === 'WAITING');
      setItems((previous) => [...previous, ...next.filter((item) => !previous.some((old) => old.handoff_request_id === item.handoff_request_id))]);
      setCursor(typeof result.next_cursor === 'string' ? result.next_cursor : null); setPaginated(true); setError('');
    } catch { if (version === readVersion.current) setError('Không thể tải thêm hàng chờ.'); }
    finally { lock.current = false; setBusy(false); }
  }
  async function claim(id: string, key: string = crypto.randomUUID()) {
    if (lock.current) return;
    lock.current = true; claiming.current = true; setClaimingId(id); setBusy(true); setCanRetry(false);
    readVersion.current += 1; refreshing.current = false;
    try {
      const result = await gateway.claim(id, key);
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== key || result.operation !== 'CLAIM_HANDOFF') throw new Error('Operation mismatch');
        updatePending({ id, key }); setError('Đang xử lý yêu cầu nhận hỗ trợ.'); return;
      }
      if (!openClaimed(id, result)) {
        updatePending(null); await refresh(); setError('Yêu cầu đã thay đổi hoặc được người khác nhận.');
      }
    } catch (error) {
      if (error instanceof ApiError && ['HANDOFF_ALREADY_CLAIMED', 'HANDOFF_NOT_WAITING'].includes(error.code ?? '')) {
        updatePending(null); await refresh(); setError('Yêu cầu đã thay đổi hoặc được người khác nhận.');
      } else { updatePending({ id, key }); setError('Chưa xác định được kết quả nhận hỗ trợ.'); }
    } finally { claiming.current = false; lock.current = false; setClaimingId(null); setBusy(false); }
  }
  async function checkClaim() {
    if (!pending || lock.current) return;
    lock.current = true; setBusy(true); setCanRetry(false);
    try {
      const operation = await rides.getOperation(pending.key, 'CLAIM_HANDOFF').catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 404) {
          setCanRetry(true); setError('Không tìm thấy yêu cầu. Có thể gửi lại cùng mã.');
          return null;
        }
        throw error;
      });
      if (!operation) return;
      if (operation.status === 'SUCCEEDED') {
        const ticket = await gateway.get(pending.id).catch((error: unknown) => {
          if (error instanceof ApiError && [403, 404].includes(error.status ?? 0)) return null;
          throw error;
        });
        if (!ticket || !openClaimed(pending.id, ticket)) {
          updatePending(null); await refresh(); setError('Ca đã được xử lý hoặc bác không còn quyền xem ca này.');
        }
      } else if (operation.status === 'FAILED') {
        updatePending(null); await refresh(); setError('Yêu cầu nhận hỗ trợ đã thất bại.');
      } else setError('Yêu cầu nhận hỗ trợ đang xử lý.');
    } catch {
      setError('Không thể kiểm tra yêu cầu nhận hỗ trợ.');
    } finally { lock.current = false; setBusy(false); }
  }
  const reduced = useReducedMotion();
  const waiting = [...items];
  waiting.sort((a, b) => (Date.parse(String(a.created_at)) - Date.parse(String(b.created_at))) * (order === 'oldest' ? 1 : -1));
  const oldest = items.reduce<string | undefined>((first, item) => typeof item.created_at === 'string' && (!first || Date.parse(item.created_at) < Date.parse(first)) ? item.created_at : first, undefined);
  return <div className="operator-queue-desktop" data-frame="O1">
    <nav className="queue-navigation operator-sidebar urban-map-surface" aria-label="Không gian tổng đài viên">
      <SidebarControls label="điều hướng tổng đài" icon="list" />
      <UrbanMapArtwork surface="neutral" />
      <strong className="operator-sidebar-label">KHÔNG GIAN LÀM VIỆC</strong>
      {Object.entries(operatorNavigation).map(([id, item]) => {
        const disabled = id !== 'queue' && (!!claimingId || !!pending);
        return <Link key={id} to={item.to} className="button button-ghost" aria-current={view === id ? 'page' : undefined}
          aria-disabled={disabled || undefined} onClick={event => { if (disabled) event.preventDefault(); }}>
          <span className="nav-tile"><DesktopIcon name={item.icon} /></span>
          <span>{item.label}</span>
          {id === 'queue' && <span className="badge">{items.length}</span>}
        </Link>;
      })}
      <p className="operator-privacy-card"><DesktopIcon name="shield" size={22} /><span><strong>Chế độ bảo mật đang bật</strong>Trước khi nhận, hàng chờ chỉ hiện thông tin tối thiểu của yêu cầu.</span></p>
    </nav>
    <div className="queue-content operator-queue-main">
    {view !== 'queue' ? <OperatorAssignments key={view} view={view} /> : <>
    <motion.div className="page-heading operator-page-head movie-motion" {...panelMotion}>
      <div><span className="queue-kicker"><DesktopIcon name="headset" size={19} /> HỖ TRỢ KHÁCH HÀNG</span><h1>{operatorNavigation.queue.label}</h1><p>Nhận yêu cầu và xem ngữ cảnh của khách trong ca được phân công.</p></div>
      <button className="button button-secondary gsm:focus-visible:outline-offset-2! gsm:enabled:motion-safe:active:translate-y-px" disabled={busy || loading || !!pending}
        onClick={() => { void refresh(); }}><DesktopIcon name="route" /> {hasNewRequests ? 'Có ca mới' : 'Tải lại hàng chờ'}</button>
    </motion.div>
    <dl className="queue-stats operator-queue-metrics">
      <div className="queue-metric-priority"><span className="metric-icon waiting" aria-hidden="true"><DesktopIcon name="clock" size={23} /></span><dt>Đang chờ (đã tải)</dt><dd>{loading ? '…' : String(items.length).padStart(2, '0')}</dd></div>
      <div><span className="metric-icon longest" aria-hidden="true"><DesktopIcon name="headset" size={23} /></span><dt>Chờ lâu nhất</dt><dd>{loading ? '…' : waitLabel(oldest, now) || 'Chưa có dữ liệu'}</dd></div>
      <div><span className="metric-icon resolved" aria-hidden="true"><DesktopIcon name="check" size={23} /></span><dt>Đã xử lý hôm nay</dt><dd>{resolvedCount ?? 'Chưa có dữ liệu'}</dd></div>
    </dl>
    <section className="panel stack queue-worklist operator-table-card" aria-label={operatorNavigation.queue.label}>
      {blocker.state === 'blocked' && <div className="notice"><p>Hãy kiểm tra yêu cầu trước khi chuyển trang.</p><button className="button button-secondary" onClick={() => blocker.reset()}>Ở lại trang</button></div>}
      {error && <p role="alert">{error}</p>}
      {pending && <div><button className="button button-secondary" disabled={busy} onClick={() => { void checkClaim(); }}>Kiểm tra yêu cầu nhận</button>
        {canRetry && <button className="button button-secondary" disabled={busy} onClick={() => { setCanRetry(false); void claim(pending.id, pending.key); }}>Gửi lại yêu cầu nhận</button>}</div>}
      {loading && <p role="status" className="queue-loading"><span aria-hidden="true" className="movie-loading-bar" />Đang tải hàng chờ…</p>}
      <div className="queue-toolbar">
        <div><h2>Khách đang chờ</h2>{loadedAt && <span className="queue-updated" role="status">{hasNewRequests ? 'Có ca mới. Bấm cập nhật để xem.' : `Cập nhật lúc ${loadedAt}`}</span>}</div>
        <label className="queue-search"><DesktopIcon name="search" size={19} /><span className="sr-only">Tìm trong hàng chờ</span><input value={filter} maxLength={100} onChange={(event) => {
          const value = event.target.value;
          if (value === filter) return;
          readVersion.current += 1; refreshing.current = false;
          setFilter(value); setItems([]); setCursor(null); setPaginated(false); setError(''); setLoading(true);
        }} type="search" placeholder="Mã yêu cầu hoặc lý do" /></label>
        <label className="queue-sort"><span className="sr-only">Sắp xếp</span><select value={order} onChange={(event) => setOrder(event.target.value === 'oldest' ? 'oldest' : 'newest')}>
          <option value="oldest">Cũ nhất trước</option><option value="newest">Mới nhất trước</option>
        </select></label>
      </div>
      {!loading && !error && !items.length && <p className="queue-empty">{filter.trim() ? 'Không tìm thấy yêu cầu phù hợp.' : 'Chưa có yêu cầu chờ.'}</p>}
      {!!waiting.length && <div className="queue-results" role="region" aria-label="Danh sách yêu cầu" tabIndex={0}><table className="queue-table">
        <thead><tr><th scope="col">Yêu cầu</th><th scope="col">Lý do chuyển tiếp</th><th scope="col">Ngữ cảnh</th><th scope="col">Thời gian chờ</th><th scope="col">Thao tác</th></tr></thead>
        <tbody>{waiting.map((item) => {
          const [reason, unclear] = reasons[String(item.reason_code)] ?? ['Yêu cầu hỗ trợ', false];
          const wait = waitLabel(item.created_at, now);
          return <tr key={String(item.handoff_request_id)}>
            <th scope="row"><span className="queue-request"><span className="queue-avatar" aria-hidden="true"><DesktopIcon name="user" /></span>
              <span><strong>#{String(item.handoff_request_id).slice(0, 8)}</strong><small>{clock(item.created_at) ? `Gửi lúc ${clock(item.created_at)}` : 'Chưa có thời điểm gửi'}</small></span></span></th>
            <td><span className={`transfer-reason${unclear ? ' unclear' : ''}`}>{reason}</span><small className="queue-status">{statusLabel(item.status)}</small></td>
            <td><span className="queue-context-locked"><DesktopIcon name="shield" size={17} /> Xem sau khi nhận</span></td>
            <td className="wait-duration-cell">{wait ? <><strong>{wait}</strong><small>{wait.includes('h') ? 'đã chờ' : 'phút chờ'}</small></> : 'Chưa có dữ liệu'}</td>
            <td><motion.button className="button button-primary accept-support-button" disabled={busy || !!pending}
              {...(reduced || busy || pending ? {} : buttonPressMotion)} onClick={() => { void claim(String(item.handoff_request_id)); }}><DesktopIcon name="headset" /> {claimingId === item.handoff_request_id ? 'Đang nhận…' : 'Nhận hỗ trợ'}</motion.button></td>
          </tr>;
        })}</tbody>
      </table></div>}
      <footer className="queue-footer"><span>{waiting.length} yêu cầu đã tải</span>
        {cursor && <button className="button button-secondary" disabled={busy || !!pending} onClick={() => { void loadMore(); }}>Tải thêm</button>}</footer>
    </section>
    </>}
    </div>
  </div>;
}
