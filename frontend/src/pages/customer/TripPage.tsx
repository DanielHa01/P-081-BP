import { SidebarControls } from '@/shared/ui/SidebarControls';
import { useTheme } from '@/shared/theme/ThemeProvider';
import { UrbanMapCardArtwork } from '@/shared/ui/UrbanMapArtwork';
import { animate, motion, useReducedMotion } from 'framer-motion';
import { panelMotion, resultMotion } from '@/shared/motion/movie-motion';
import { BookingCancellation, BookedTripMap, ConfirmedBookingScreen, assignmentDetails, bookedStop, bookingAddress, bookingAssignment, publicBookingCode, publicServiceName, useRideGateway, type BookingFilters, type RideObject } from '@/modules/booking';
import { useEffect, useId, useRef, useState, useSyncExternalStore, type Ref } from 'react';
import { env } from '@/shared/config';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/shared/api';
import { usePendingNavigation } from '@/shared/lib/usePendingNavigation';
import { statusLabel } from '@/shared/ui/statusLabel';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import './trips-screen.css';
import '@/shared/styles/workspace-action-utilities.css';

type PendingCommand = { operation: string; key: string; run: () => Promise<RideObject>; apply: (data: RideObject) => Promise<void> | void };

function isDesktop() { return window.matchMedia?.('(min-width: 981px)').matches ?? true; }
function subscribeDesktop(listener: () => void) {
  const query = window.matchMedia?.('(min-width: 981px)');
  query?.addEventListener('change', listener);
  return () => query?.removeEventListener('change', listener);
}

function parseList(value: RideObject): { items: RideObject[]; cursor: string | null; hasMore: boolean } {
  if (!Array.isArray(value.items) || typeof value.has_more !== 'boolean' ||
      (value.next_cursor !== null && typeof value.next_cursor !== 'string') || (value.has_more && !value.next_cursor) ||
      value.items.some((item: unknown) => !item || typeof item !== 'object' || Array.isArray(item) ||
        !('kind' in item) || item.kind !== 'BOOKING' || !('booking_id' in item) || typeof item.booking_id !== 'string' ||
        !('booking_code' in item) || typeof item.booking_code !== 'string' || !('status' in item) ||
        !['PENDING_DISPATCH', 'CONFIRMED', 'NO_VEHICLE', 'FAILED', 'CANCELLED'].includes(String(item.status)))) {
    throw new Error('Invalid booking list');
  }
  return { items: value.items as RideObject[], cursor: value.next_cursor as string | null, hasMore: value.has_more };
}

const money = (value: number) => `${value.toLocaleString('vi-VN')} đ`;
const km = (meters: number) => `${(meters / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km`;
const tripDate = (value: string) => new Date(value).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' });
const basisLabel = (basis: unknown) => basis === 'PROJECT_DEMO' ? 'Giá chốt' : basis === 'PUBLIC_REFERENCE_ESTIMATE' ? 'Giá tham khảo' : 'Chưa có thông tin nguồn giá';
const PAGE_SIZE = 2;
const shortVehicle = (item: RideObject) => item.vehicle_category === 'MOTORBIKE' ? 'Xe máy' : item.vehicle_category === 'CAR' ? 'Ô tô' : publicServiceName(item.service_name) || 'Chưa có thông tin xe';
const statusTone = (status: unknown) => status === 'CONFIRMED' ? 'booked' : status === 'PENDING_DISPATCH' ? 'processing' : 'failed';
const tripStatus = (status: unknown) => status === 'CANCELLED' ? 'Đã hủy' : statusLabel(status);
function scrollContainer(element?: HTMLElement) {
  for (let node = element?.parentElement; node && node !== document.body; node = node.parentElement) {
    if (node.scrollHeight > node.clientHeight && /auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return null;
}

export function TripPage() {
  const gateway = useRideGateway();
  const navigate = useNavigate();
  const location = useLocation();
  const searchParams = new URLSearchParams(location.search);
  const explicitId = searchParams.get('bookingId');
  const showDriver = !!explicitId && searchParams.get('view') === 'driver';
  const [detailVersion, setDetailVersion] = useState(0);
  const [detailState, setDetailState] = useState<{ id: string; version: number; key: string; item?: RideObject; error?: string; retryable?: boolean } | null>(null);
  const listReturn = useRef<{ node: HTMLElement | null; top: number } | null>(null);
  function selectBooking(id: string | null) {
    if (rebooking.current || pending || id === explicitId) return;
    if (id && !explicitId) {
      const node = scrollContainer(listButtons.current.get(id));
      listReturn.current = { node, top: node?.scrollTop ?? window.scrollY };
    }
    const params = new URLSearchParams(location.search);
    params.delete('view');
    if (id) params.set('bookingId', id);
    else params.delete('bookingId');
    navigate({ pathname: location.pathname, search: params.toString() });
    if (!desktop && id) window.scrollTo(0, 0);
  }
  const [clipboard, setClipboard] = useState<{ id: string; copied: boolean; message: string } | null>(null);
  const [filters, setFilters] = useState<BookingFilters>({});
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<BookingFilters['status']>();
  const [listVersion, setListVersion] = useState(0);
  const [listPage, setListPage] = useState(0);
  const [items, setItems] = useState<RideObject[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [writing, setWriting] = useState(false);
  const rebooking = useRef(false);
  const mounted = useRef(false);
  const desktop = useSyncExternalStore(subscribeDesktop, isDesktop, () => false);
  const loadedPages = Math.ceil(items.length / PAGE_SIZE);
  const shownItems = items.slice(listPage * PAGE_SIZE, (listPage + 1) * PAGE_SIZE);
  const detailId = explicitId ?? (desktop && !loading && typeof shownItems[0]?.booking_id === 'string' ? shownItems[0].booking_id : null);
  function changePage(index: number) {
    setListPage(index);
    if (desktop && explicitId && items.some(item => item.booking_id === explicitId) &&
        !items.slice(index * PAGE_SIZE, (index + 1) * PAGE_SIZE).some(item => item.booking_id === explicitId)) selectBooking(null);
  }
  const [pending, setPending] = useState<PendingCommand | null>(null);
  const [canRetry, setCanRetry] = useState(false);
  const lock = useRef(false);
  const blocking = useRef(false);
  const listHeading = useRef<HTMLHeadingElement>(null);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const reopenedScreen = useRef<HTMLElement>(null);
  const listButtons = useRef(new Map<string, HTMLButtonElement>());
  const previousSelection = useRef<string | null>(null);
  const listScroll = useRef<ReturnType<typeof animate> | null>(null);
  const reduced = useReducedMotion();
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; listScroll.current?.stop(); };
  }, []);

  function backToList() { selectBooking(null); }

  const blocker = usePendingNavigation(writing || !!pending, () => rebooking.current || blocking.current);
  function updatePending(value: PendingCommand | null) { blocking.current = !!value; setPending(value); }
  async function runCommand(command: PendingCommand) {
    try {
      const result = await command.run();
      if (!mounted.current) return;
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== command.key || result.operation !== command.operation) throw new Error('Operation mismatch');
        updatePending(command); setError('Yêu cầu đang xử lý.'); return;
      }
      updatePending(null); setCanRetry(false); await command.apply(result);
    } catch (error) {
      if (!mounted.current) return;
      if (error instanceof ApiError && error.status && error.status >= 400 && error.status < 500) throw error;
      updatePending(command); setError('Chưa xác định được kết quả yêu cầu.');
    }
  }
  async function checkPending() {
    if (!pending || lock.current) return;
    lock.current = true; rebooking.current = true; setWriting(true); setBusy(true);
    try {
      const operation = await gateway.getOperation(pending.key, pending.operation);
      if (operation.status === 'SUCCEEDED') await runCommand(pending);
      else if (operation.status === 'FAILED') { updatePending(null); setError('Yêu cầu đã thất bại.'); }
      else setError('Yêu cầu đang xử lý.');
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) { setCanRetry(true); setError('Chưa tìm thấy yêu cầu. Có thể gửi lại cùng mã.'); }
      else setError('Không thể kiểm tra trạng thái yêu cầu.');
    } finally { rebooking.current = false; lock.current = false; setWriting(false); setBusy(false); }
  }
  async function retryPending() {
    if (!pending || lock.current) return;
    lock.current = true; rebooking.current = true; setWriting(true); setBusy(true);
    try { await runCommand(pending); }
    catch { updatePending(null); setError('Yêu cầu bị từ chối.'); }
    finally { rebooking.current = false; lock.current = false; setWriting(false); setBusy(false); }
  }
  async function loadMore() {
    if (!cursor || lock.current || pending) return;
    lock.current = true;
    setBusy(true); setError('');
    try {
      const result = await gateway.listBookings(cursor, filters);
      const page = parseList(result);
      setItems((previous) => [...previous, ...page.items.filter((item) => !previous.some((old) => old.booking_id === item.booking_id))]);
      setHasMore(page.hasMore); setCursor(page.cursor);
    } catch { setError('Không thể tải thêm chuyến. Hãy thử lại bằng nút Tải thêm.'); }
    finally { lock.current = false; setBusy(false); }
  }
  function refreshList(nextFilters: BookingFilters = filters) {
    if (lock.current || pending) return;
    if (explicitId) selectBooking(null);
    setListPage(0);
    setLoading(true); setError(''); setItems([]); setCursor(null); setHasMore(false); setFilters(nextFilters);
    setListVersion((version) => version + 1);
  }
  async function rebook(bookingId: string) {
    if (lock.current || pending) return;
    lock.current = true; rebooking.current = true; setWriting(true); setBusy(true); setError('');
    try {
      const callKey = crypto.randomUUID();
      await runCommand({ operation: 'CREATE_CALL', key: callKey, run: () => gateway.createCall(callKey), apply: async (call) => {
      if (typeof call.call_session_id !== 'string' || typeof call.context_revision !== 'number') throw new Error('Call pending');
      const callId = call.call_session_id; const revision = call.context_revision; const rebookKey = crypto.randomUUID();
      await runCommand({ operation: 'REBOOK', key: rebookKey, run: () => gateway.rebook(bookingId, callId, revision, rebookKey), apply: (result) => {
      if (typeof result.call_session_id !== 'string' || typeof result.context_revision !== 'number') throw new Error('Rebook pending');
      rebooking.current = false;
      navigate('/customer/call', { state: { rebookCallId: result.call_session_id } });
      } });
      } });
    } catch { setError('Chưa thể đặt lại. Vui lòng kiểm tra kết nối hoặc trạng thái yêu cầu.'); }
    finally { rebooking.current = false; lock.current = false; setBusy(false); setWriting(false); }
  }
  useEffect(() => {
    let active = true;
    gateway.listBookings(undefined, filters).then((result) => {
      const page = parseList(result);
      if (active) { setItems(page.items); setHasMore(page.hasMore); setCursor(page.cursor); }
    }).catch(() => { if (active) setError('Không thể tải danh sách chuyến.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [gateway, filters, listVersion]);
  useEffect(() => {
    if (!detailId) return;
    let active = true;
    gateway.getBooking(detailId).then((item) => {
      if (item.kind !== 'BOOKING' || item.booking_id !== detailId) throw new Error('Invalid booking');
      if (active) setDetailState({ id: detailId, version: detailVersion, key: location.key, item });
    }).catch((failure: unknown) => {
      if (!active) return;
      const unavailable = failure instanceof ApiError && [403, 404].includes(failure.status ?? 0);
      setDetailState({ id: detailId, version: detailVersion, key: location.key, retryable: !unavailable, error: unavailable
        ? 'Không tìm thấy chuyến hoặc bác không có quyền xem chuyến này.'
        : 'Chưa tải được chi tiết chuyến.' });
    });
    return () => { active = false; };
  }, [gateway, detailId, detailVersion, location.key]);
  const detail = detailId && detailState?.id === detailId && detailState.version === detailVersion && detailState.key === location.key ? detailState : null;
  useEffect(() => {
    if (explicitId) {
      previousSelection.current = explicitId;
      detailHeading.current?.focus({ preventScroll: true });
      if (showDriver && window.matchMedia?.('(max-width: 1000px)').matches) {
        reopenedScreen.current?.querySelector('[data-map-pane]')?.scrollIntoView?.({ block: 'center', behavior: 'instant' });
      }
    } else if (previousSelection.current) {
      const target = listButtons.current.get(previousSelection.current) ?? listHeading.current;
      previousSelection.current = null;
      if (!target) return;
      target.focus({ preventScroll: true });
      const saved = listReturn.current;
      listReturn.current = null;
      if (saved?.node?.isConnected) saved.node.scrollTop = saved.top;
      else if (saved && !saved.node && window.scrollY !== saved.top) window.scrollTo(0, saved.top);
      const bounds = target.getBoundingClientRect();
      if (bounds.top < 0 || bounds.bottom > window.innerHeight) {
        const top = Math.max(0, window.scrollY + bounds.top - 20);
        listScroll.current?.stop();
        if (reduced) window.scrollTo(0, top);
        else listScroll.current = animate(window.scrollY, top, {
          duration: 0.9,
          ease: [0.16, 1, 0.3, 1],
          onUpdate: (latest) => window.scrollTo(0, latest),
        });
      }
    }
  }, [explicitId, showDriver, detail?.item, detail?.error, reduced]);

  async function copyBookingCode(id: string, code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setClipboard({ id, copied: true, message: 'Đã sao chép mã chuyến.' });
      return true;
    } catch {
      setClipboard({ id, copied: false, message: 'Không thể sao chép mã chuyến.' });
      return false;
    }
  }
  function updateCancelled(item: RideObject) {
    setDetailState(previous => previous?.id === item.booking_id && previous?.item ? { ...previous, item } : previous);
    setItems(previous => previous.flatMap(trip => trip.booking_id !== item.booking_id ? [trip]
      : !filters.status || filters.status === 'CANCELLED' ? [item] : []));
    requestAnimationFrame(() => detailHeading.current?.focus({ preventScroll: true }));
  }
  if (showDriver && detail?.item?.status === 'CONFIRMED' && bookingAssignment(detail.item)) {
    const booking = detail.item;
    return <div className="customer-ride desktop-call">
      <section ref={reopenedScreen} className="booking-stage" data-stage="result" data-frame="C6" aria-label="Vị trí xe và đường tới điểm đón">
        <ConfirmedBookingScreen key={detail.id} booking={booking} gateway={gateway} demo={env.demo} headingRef={detailHeading}
          copied={clipboard?.id === detail.id && clipboard.copied} onCopy={() => copyBookingCode(detail.id, publicBookingCode(booking.booking_code))}
          actions={<>
            <Link className="button button-secondary" to="/customer/call" state={{ returnToCallHome: true }}><DesktopIcon name="arrow" size={20} /> Đặt chuyến mới</Link>
            <BookingCancellation booking={booking} gateway={gateway} onCancelled={item => {
              updateCancelled(item);
              navigate({ pathname: location.pathname, search: new URLSearchParams({ bookingId: detail.id }).toString() }, { replace: true });
            }} />
          </>} />
      </section>
    </div>;
  }
  const listed = filters.code || filters.status;
  return <div className="trips-screen-frame" data-frame={explicitId ? 'C9' : 'C8'}><div className="my-trips-layout">
    <section className="trip-master-column urban-map-card" aria-label="Danh sách booking" data-focused={!explicitId}>
      <SidebarControls label="danh sách chuyến" icon="list" minWidth={1029} />
      <UrbanMapCardArtwork />
      <motion.header className="movie-motion" {...panelMotion}>
        <span className="trips-kicker"><DesktopIcon name="route" size={19} /> Lịch sử hành trình</span>
        <h1 ref={listHeading} tabIndex={-1}>Chuyến của tôi</h1>
        <p>Xem lại và đặt lại chuyến đã lưu.</p>
      </motion.header>
      <form className="trip-search-form" onSubmit={(event) => { event.preventDefault(); refreshList({ code: search.trim().replace(/[‐‑‒–—−]/g, '-').toUpperCase(), status }); }}>
        <div className="trip-code-search">
          <DesktopIcon name="search" size={21} />
          <input value={search} autoCapitalize="characters" spellCheck={false} onChange={(event) => setSearch(event.target.value)} type="search"
            aria-label="Tìm mã chuyến" placeholder="Nhập mã chuyến chính xác" />
          {search && <button type="button" className="trip-search-clear" aria-label="Xóa tìm kiếm" onClick={() => setSearch('')}>×</button>}
        </div>
        <div className="trip-list-caption">
          <strong>{loading ? 'Đang tải…' : `${items.length} chuyến${hasMore ? ' gần đây' : ''}`}</strong>
          <select aria-label="Trạng thái" value={status ?? ''} onChange={(event) => setStatus((event.target.value || undefined) as BookingFilters['status'])}>
            <option value="">Tất cả trạng thái</option><option value="CONFIRMED">Đã xác nhận</option>
            <option value="PENDING_DISPATCH">Đang xử lý</option><option value="NO_VEHICLE">Chưa tìm được xe</option><option value="FAILED">Thất bại</option>
            <option value="CANCELLED">Đã hủy</option>
          </select>
          <button className="trip-search-submit" disabled={busy || loading || !!pending}>Tìm chuyến</button>
        </div>
      </form>
      {env.demo && <p className="trips-notice">Booking demo, điều phối mô phỏng.</p>}
      {loading && <p className="sr-only" role="status">Đang tải…</p>}
      {error && <div className="trips-alert" role="alert"><p>{error}</p>{!pending && !hasMore && <button className="button button-secondary" disabled={loading || busy} onClick={() => { void refreshList(); }}>Thử tải lại</button>}</div>}
      {pending && <div className="trips-alert"><button className="button button-secondary" disabled={busy} onClick={() => { void checkPending(); }}>Kiểm tra yêu cầu đặt lại</button>
        {canRetry && <button className="button button-secondary" disabled={busy} onClick={() => { void retryPending(); }}>Gửi lại cùng mã yêu cầu</button>}</div>}
      {blocker.state === 'blocked' && <div className="trips-alert"><p>Hãy kiểm tra yêu cầu trước khi chuyển trang.</p><button className="button button-secondary" onClick={() => blocker.reset()}>Ở lại trang</button></div>}
      <div className="desktop-trip-list">
        {!loading && !error && items.length === 0 && <div className="no-trip-result">
          <DesktopIcon name="route" size={29} />
          <strong>{listed ? 'Không tìm thấy chuyến khớp bộ lọc.' : 'Chưa có chuyến nào.'}</strong>
          {listed ? <p>Bác vui lòng kiểm tra và nhập lại mã.</p> : <Link className="text-link" to="/customer/call">Bắt đầu cuộc gọi</Link>}
        </div>}
        {!loading && shownItems.map((item, index) => {
          const id = String(item.booking_id), code = publicBookingCode(item.booking_code), selected = detailId === id;
          const assignment = bookingAssignment(item);
          const vehicleSummary = [assignment?.vehicle, assignment?.plate || assignment?.fleetNumber, assignment?.driver || assignment?.driverRef].filter(Boolean).join(' · ');
          return <article key={id} className={`desktop-trip-card${selected ? ' selected' : ''}`}>
            <motion.div className="desktop-trip-card-top movie-motion" {...(!reduced && index < 4 ? resultMotion(index) : {})}>
              <span><strong>{code}</strong>{typeof item.created_at === 'string' && <small>{tripDate(item.created_at)}</small>}</span>
              <span className={`trip-status ${statusTone(item.status)}`}><i aria-hidden="true" /><span className="sr-only">Trạng thái: </span>{tripStatus(item.status)}</span>
            </motion.div>
            <div className="master-trip-route">
              <span className="master-route-rail" aria-hidden="true"><i /><b /><i /></span>
              <p><span className="sr-only">Điểm đón: </span><strong title={bookingAddress(item.pickup)}>{bookingAddress(item.pickup)}</strong>
                <span className="sr-only">Điểm đến: </span><strong title={bookingAddress(item.dropoff)}>{bookingAddress(item.dropoff)}</strong></p>
            </div>
            <div className="desktop-trip-card-bottom">
              <span><DesktopIcon name={item.vehicle_category === 'MOTORBIKE' ? 'scooter' : 'car'} size={19} />{shortVehicle(item)}</span>
              <strong>{typeof item.fare_vnd === 'number' ? money(item.fare_vnd) : 'Chưa có giá'}</strong>
            </div>
            {vehicleSummary && <p className="gsm:my-1 gsm:text-sm">{vehicleSummary}</p>}
            <button type="button" className="trip-card-open" aria-label={`Xem chi tiết ${code}`} aria-pressed={explicitId === id} aria-current={selected ? 'true' : undefined}
              ref={(node) => { if (node) listButtons.current.set(id, node); else listButtons.current.delete(id); }}
              disabled={busy || !!pending} onClick={() => selectBooking(id)} />
            <span className="master-card-arrow" aria-hidden="true"><DesktopIcon name="chevron" size={20} /></span>
          </article>;
        })}
      </div>
      {(loadedPages > 1 || hasMore) && <nav className="trip-pagination" aria-label="Phân trang chuyến đi">
        <button type="button" disabled={busy || !!pending || listPage === 0} onClick={() => changePage(listPage - 1)} aria-label="Trang trước">‹</button>
        {Array.from({ length: loadedPages }, (_, index) => index).filter(index => Math.abs(index - listPage) <= 2).map(index =>
          <button key={index} type="button" disabled={busy || !!pending} aria-current={index === listPage ? 'page' : undefined} aria-label={`Trang ${index + 1}`} onClick={() => changePage(index)}>{index + 1}</button>)}
        {listPage + 1 < loadedPages ?
          <button type="button" disabled={busy || !!pending} onClick={() => changePage(listPage + 1)} aria-label="Trang sau">›</button> :
          hasMore ? <button type="button" disabled={busy || !!pending || !cursor} onClick={() => { void loadMore(); }} aria-label="Tải thêm" title="Tải thêm chuyến">›</button> :
            <button type="button" disabled aria-label="Trang sau">›</button>}
      </nav>}
      <Link className="trip-list-help" to="/customer/call" state={{ focusSupport: true }}>
        <DesktopIcon name="headset" size={22} />
        <p>Không tìm thấy chuyến?</p>
        <DesktopIcon name="chevron" size={19} />
      </Link>
    </section>
    <article className="trip-detail-column" aria-label="Chi tiết booking">
      {detail?.item ? <TripDetail key={detail.id} headingRef={detailHeading} item={detail.item} busy={busy || !!pending}
        copied={clipboard?.id === detail.id ? clipboard.message : null}
        onCancelled={updateCancelled}
        onCopy={() => { void copyBookingCode(detail.id, publicBookingCode(detail.item?.booking_code)); }}
        onRebook={() => { void rebook(detail.id); }} onBack={explicitId ? backToList : undefined} backLocked={writing || !!pending} />
        : <div className="trip-detail-empty">
          <DesktopIcon name="list" size={30} />
          {detailId && <h2 ref={detailHeading} tabIndex={-1}>Chi tiết chuyến</h2>}
          <p role={detail?.error ? 'alert' : detailId ? 'status' : undefined}>{detail?.error ?? (detailId ? 'Đang tải chi tiết…' : 'Chọn một chuyến để xem chi tiết.')}</p>
          {detail?.retryable && <button className="button button-secondary" onClick={() => setDetailVersion((version) => version + 1)}>Thử lại chi tiết</button>}
          {explicitId && <button className="button button-secondary trip-back-to-list" disabled={writing || !!pending} onClick={backToList}>Về danh sách</button>}
        </div>}
    </article>
  </div></div>;
}

function TripDetail({ headingRef, item, busy, copied, onCopy, onRebook, onBack, backLocked, onCancelled }: {
  headingRef: Ref<HTMLHeadingElement>; item: RideObject; busy: boolean; copied: string | null; onCopy: () => void; onRebook: () => void; onBack?: () => void; backLocked: boolean;
  onCancelled: (booking: RideObject) => void;
}) {
  const gateway = useRideGateway();
  const dark = useTheme().resolvedTheme === 'dark';
  const reduced = useReducedMotion();
  const receipt = useRef<HTMLDialogElement>(null);
  const receiptTitle = useId();
  const [mapFocus, setMapFocus] = useState<{ stop: 'pickup' | 'dropoff'; point: { lat: number; lng: number } }>();
  const mapId = useId();
  const route = item.route as Record<string, unknown> | undefined;
  const assignment = bookingAssignment(item);
  const vehicleDetails = assignmentDetails(assignment);
  const distance = typeof route?.distance_m === 'number' ? km(route.distance_m) : null;
  const duration = typeof route?.duration_s === 'number' ? `${Math.ceil(route.duration_s / 60)} phút` : null;
  const code = publicBookingCode(item.booking_code);
  const pickup = bookedStop(item.pickup), dropoff = bookedStop(item.dropoff);
  const total = typeof item.fare_vnd === 'number' ? money(item.fare_vnd) : 'Chưa có thông tin';
  return <div className="trip-detail-document">
    <motion.header className="desktop-detail-head movie-motion" {...panelMotion}>
      <div>
        <span className="trips-kicker">Chi tiết chuyến đi</span>
        <div className="trip-summary-code">
          <h2 ref={headingRef} tabIndex={-1}>{code || 'Chưa có mã'}</h2>
          {code && <button type="button" className="back-list-button trip-copy-button" onClick={onCopy}><DesktopIcon name="copy" size={17} /> Sao chép mã</button>}
        </div>
        {typeof item.created_at === 'string' && <p>{tripDate(item.created_at)}</p>}
        {copied && <p className="trip-copy-status" role="status">{copied}</p>}
      </div>
      <div className="trip-summary-total">
        <span className={`detail-status-badge ${statusTone(item.status)}`} role="status">{tripStatus(item.status)}</span>
        <strong>{total}</strong>
        {typeof item.fare_vnd === 'number' && <small>{basisLabel(item.fare_basis)}</small>}
      </div>
    </motion.header>
    <section className="trip-route-detail" aria-label="Hành trình">
      <div className="large-route-heading">
        <div><strong>Hành trình</strong></div>
        {item.status === 'CONFIRMED' && assignment && <Link className="button button-secondary"
          to={`/customer/trips?${new URLSearchParams({ bookingId: String(item.booking_id), view: 'driver' })}`}>
          <DesktopIcon name="pin" size={18} /> Xem vị trí tài xế</Link>}
        {(distance || duration) && <span className="route-verified">{[distance, duration].filter(Boolean).join(' · ')}</span>}
      </div>
      <motion.div className="trip-timeline-stops" {...(!reduced ? panelMotion : {})}>
        {([['pickup', 'Điểm đón', pickup], ['dropoff', 'Điểm đến', dropoff]] as const).map(([stop, name, address]) =>
          <section key={stop}>{address.location && env.vietmapTileKey && !env.demo
            ? <button type="button" className="back-list-button gsm:focus-visible:outline-offset-2! gsm:aria-pressed:border-[var(--call-accent)]! gsm:motion-safe:active:translate-y-px" aria-controls={mapId} aria-pressed={mapFocus?.stop === stop}
              onClick={() => { if (address.location) setMapFocus({ stop, point: address.location }); }}>{name}</button>
            : <small>{name}</small>}<p>{address.label}</p></section>)}
      </motion.div>
      <div className="trip-route-mini-map" id={mapId}>
        <BookedTripMap gateway={gateway} demo={env.demo} dark={dark} booking={item} focusStop={mapFocus} />
      </div>
    </section>
    <details className="trip-vehicle-details">
      <summary><span className="disclosure-label">Thông tin xe và người đi</span></summary>
      <dl>
        <div><dt>Loại xe</dt><dd>{publicServiceName(item.service_name) || 'Chưa có thông tin'}</dd></div>
        {vehicleDetails.map(([label, value]) => <div key={label}><dt>{label}</dt><dd className={label === 'Biển số' ? 'trip-plate' : undefined}>{value}</dd></div>)}
        {!assignment && item.status === 'CONFIRMED' && <div><dt>Trạng thái đón</dt><dd>Đang chờ thông tin xe</dd></div>}
        <div><dt>Người đi</dt><dd>{item.booking_for === 'OTHER' ? 'Đặt hộ người khác' : item.booking_for === 'SELF' ? 'Đặt cho mình' : 'Chưa có thông tin'}</dd></div>
      </dl>
    </details>
    <div className="trip-detail-actions">
      {item.status === 'CONFIRMED' && <BookingCancellation gateway={gateway} booking={item} onCancelled={onCancelled} />}
      <Link className="back-list-button call-support-button trip-support-button" to="/customer/call" state={{ focusSupport: true }}><DesktopIcon name="headset" size={20} /> Hỗ trợ chuyến đi</Link>
      {typeof item.fare_vnd === 'number' && <button type="button" className="back-list-button" onClick={() => receipt.current?.showModal()}>
        <DesktopIcon name="list" size={20} /> Xem biên lai</button>}
      <button type="button" className="desktop-rebook-button" disabled={busy} onClick={onRebook}>
        <DesktopIcon name="route" size={23} /> Đặt lại hành trình <DesktopIcon name="chevron" size={21} /></button>
      {onBack && <button type="button" className="back-list-button trip-back-to-list" disabled={backLocked} onClick={onBack}><DesktopIcon name="arrow" size={21} /> Về danh sách</button>}
    </div>
    {typeof item.fare_vnd === 'number' && <dialog ref={receipt} className="trip-receipt-dialog" aria-labelledby={receiptTitle}>
      <h2 id={receiptTitle}>Biên lai chuyến đi</h2>
      <dl>
        <div><dt>Mã chuyến</dt><dd>{code}</dd></div>
        <div><dt>Hành trình</dt><dd>{pickup.label} → {dropoff.label}</dd></div>
        <div><dt>Tổng cước đã lưu</dt><dd>{total}</dd></div>
        <div><dt>Trạng thái chuyến</dt><dd>{tripStatus(item.status)}</dd></div>
        {vehicleDetails.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      </dl>
      <form method="dialog"><button className="button button-secondary">Đóng</button></form>
    </dialog>}
  </div>;
}
