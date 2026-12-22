import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { skipToken, useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { assignmentDetails, bookingAssignment, publicBookingCode, publicServiceName, useFreshPosition, bookingAddress, RouteMap, useRideGateway, type RideObject, type ServiceOption } from '@/modules/booking';
import { sharedLocation, useSupportGateway, WaitingContext, type SharedLocation, type SupportObject } from '@/modules/handoff';
import { useTheme } from '@/shared/theme/ThemeProvider';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { statusLabel } from '@/shared/ui/statusLabel';
import { locationMeasurement, useLiveSupportLocation } from './useLiveSupportLocation';

const money = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' });
const time = new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
const object = (value: unknown): RideObject => value && typeof value === 'object' ? value as RideObject : {};
type ShareStep = 'locating' | 'sending' | 'success' | 'error';

export function SupportJourney({ ticket, syncMessage, setVoiceDock, end, onUpdate, sharingOpen }: {
  ticket: SupportObject | null; syncMessage: string; setVoiceDock: (element: HTMLDivElement | null) => void; end?: ReactNode;
  onUpdate: (message: string) => void;
  sharingOpen: boolean;
}) {
  const gateway = useSupportGateway();
  const rides = useRideGateway();
  const dark = useTheme().resolvedTheme === 'dark';
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef<AbortController | null>(null);
  const [mapOpen, setMapOpen] = useState(false);
  const [sent, setSent] = useState<{ id: string; receipt: SharedLocation } | null>(null);
  const id = typeof ticket?.handoff_request_id === 'string' ? ticket.handoff_request_id : null;
  const callId = ticket?.call_session_id;
  const context = object(ticket?.context);
  const route = object(context.route);
  const quoteId = typeof context.quote_id === 'string' ? context.quote_id : null;
  const bookingId = typeof context.booking_id === 'string' ? context.booking_id : null;
  const stored = sharedLocation(ticket?.shared_location);
  const activeTicket = sharingOpen && (ticket?.status === 'WAITING' || ticket?.status === 'CLAIMED');
  const local = sent?.id === id ? sent.receipt : null;
  const location = useFreshPosition(!activeTicket ? null : local && (!stored || local.measured_at_ms > stored.measured_at_ms) ? local : stored);
  const sharingId = activeTicket ? id : null;
  const postLocation = gateway.shareLocation;
  const shareScope = useMemo(() => ({ id: sharingId, post: postLocation }), [sharingId, postLocation]);
  const [currentShare, setShare] = useState<{ scope: typeof shareScope; step: ShareStep; message: string }>();
  const share = currentShare?.scope === shareScope ? currentShare : undefined;
  const busy = share?.step === 'locating' || share?.step === 'sending';
  const canShareLive = !!sharingId && !!postLocation && ticket?.status === 'CLAIMED';
  const live = useLiveSupportLocation(canShareLive ? sharingId : null, postLocation, (receipt) => {
    if (sharingId) setSent({ id: sharingId, receipt });
  });
  useLayoutEffect(() => () => {
    pending.current?.abort();
    pending.current = null;
  }, [shareScope]);
  const { data: quote } = useQuery({
    queryKey: ['handoff-quote', id, callId, context.context_revision, quoteId],
    queryFn: quoteId ? async () => {
      const value = await rides.getQuote(quoteId);
      if (value.call_session_id !== callId || value.quote_id !== quoteId || value.context_revision !== context.context_revision) throw new Error('Quote mismatch');
      return value;
    } : skipToken,
    refetchInterval: (query) => activeTicket && !query.state.data ? 5_000 : false,
  });
  const { data: booking } = useQuery({
    queryKey: ['handoff-booking', id, callId, bookingId],
    queryFn: bookingId ? async () => {
      const value = await rides.getBooking(bookingId);
      if (value.call_session_id !== callId || value.booking_id !== bookingId) throw new Error('Booking mismatch');
      return value;
    } : skipToken,
    refetchInterval: (query) => activeTicket && (!query.state.data || query.state.data.status === 'PENDING_DISPATCH') ? 3_000 : false,
  });
  const options = Array.isArray(quote?.options) ? quote.options as ServiceOption[] : [];
  const selectedId = booking?.selected_option_id ?? context.selected_option_id;
  const option = selectedId ? options.find((item) => item.option_id === selectedId) : options.length === 1 ? options[0] : undefined;
  const confirmed = booking?.status === 'CONFIRMED';
  const price = confirmed ? booking.fare_vnd : option?.fare_vnd;
  const metrics = object(booking?.route ?? option?.route);
  const distance = typeof metrics.distance_m === 'number' && Number.isFinite(metrics.distance_m) && metrics.distance_m >= 0
    ? `${(metrics.distance_m / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km` : null;
  const duration = typeof metrics.duration_s === 'number' && Number.isFinite(metrics.duration_s) && metrics.duration_s >= 0
    ? `${Math.ceil(metrics.duration_s / 60)} phút` : null;
  const fare = typeof price === 'number' && Number.isFinite(price) && price >= 0
    ? `${confirmed ? 'Giá chốt' : Date.parse(String(quote?.expires_at)) <= Date.now() ? 'Báo giá đã hết hạn' : context.confirmation_request_id ? 'Giá nhân viên đọc lại' : 'Dự kiến'} · ${money.format(price)}` : undefined;
  const code = publicBookingCode(booking?.booking_code);
  const receipt = code ? `${statusLabel(booking?.status)} · ${code}` : undefined;
  const assignment = bookingAssignment(booking);
  const details = assignmentDetails(assignment).map(([label, value]) => `${label}: ${value}`);
  const trip = [publicServiceName(booking?.service_name ?? option?.service_name), distance, duration, ...details,
    confirmed && !assignment ? 'Đang chờ thông tin xe' : null].filter(Boolean).join(' · ');
  const mapRoute = option?.map_route ? option : undefined;
  async function sendLocation() {
    const { id, post } = shareScope;
    if (!id || !post || pending.current || live.running) return;
    const geolocation = navigator.geolocation;
    const report = (step: ShareStep, message = '') => setShare({ scope: shareScope, step, message });
    if (!geolocation?.getCurrentPosition) {
      report('error', 'Thiết bị không hỗ trợ định vị. Bác có thể đọc địa chỉ cho nhân viên.');
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    report('locating');
    try {
      const fix = await new Promise<GeolocationPosition>((resolve, reject) => {
        geolocation.getCurrentPosition(resolve, reject, { maximumAge: 0, timeout: 10000 });
      });
      if (controller.signal.aborted) return;
      const measurement = locationMeasurement(fix);
      if (!measurement) {
        report('error', 'Không lấy được vị trí — Thử lại');
        return;
      }
      report('sending');
      const shareId = crypto.randomUUID();
      const receipt = sharedLocation(await post(id, { share_id: shareId, ...measurement }, controller.signal));
      if (controller.signal.aborted) return;
      if (receipt?.share_id !== shareId) throw new Error('Location receipt mismatch');
      setSent({ id, receipt });
      report('success', 'Đã gửi vị trí');
    } catch (error) {
      if (controller.signal.aborted) return;
      const code = error && typeof error === 'object' && 'code' in error ? error.code : null;
      const message = code === 1 ? 'Chưa được cấp quyền vị trí. Bác có thể đọc địa chỉ cho nhân viên.'
        : code === 2 || code === 3 ? 'Không lấy được vị trí — Thử lại' : 'Chưa gửi được vị trí — Thử lại';
      report('error', message);
    } finally {
      if (pending.current === controller) pending.current = null;
    }
  }
  return <WaitingContext context={context} assisted={ticket?.status === 'CLAIMED'} fare={fare} trip={trip} receipt={receipt} syncMessage={syncMessage} onUpdate={onUpdate} actions={<>
    <div className="support-journey-actions">
      {confirmed && bookingId && <Link className="button button-secondary" to={`/customer/trips?bookingId=${encodeURIComponent(bookingId)}`}>
        <DesktopIcon name="route" size={18} /> Xem chuyến đã đặt</Link>}
      {sharingId && postLocation && <button className="button button-secondary" type="button" disabled={busy}
        onClick={() => { if (live.running) live.refresh(); else void sendLocation(); }}>
        <DesktopIcon name="pin" size={18} /> {share?.step === 'locating' ? 'Đang lấy vị trí…' : share?.step === 'sending' ? 'Đang gửi vị trí…' : 'Gửi vị trí hiện tại'}
      </button>}
      {canShareLive && <>
        <button className="button button-secondary" type="button" disabled={busy} aria-describedby="support-live-location"
          onClick={() => {
            if (live.running) live.stop();
            else if (!pending.current) {
              setShare(undefined);
              live.start(location?.measured_at_ms);
            }
          }}>
          <DesktopIcon name="pin" size={18} /> {live.running ? 'Dừng chia sẻ trực tiếp' : 'Chia sẻ vị trí trực tiếp'}
        </button>
        <p id="support-live-location" role="status">{live.message || 'Tự gửi vị trí mới cho nhân viên phụ trách cho đến khi bác dừng chia sẻ hoặc rời màn hỗ trợ.'}</p>
      </>}
      <button className="button button-secondary" type="button" onClick={() => {
        dialog.current?.showModal();
        setMapOpen(true);
      }}><DesktopIcon name="route" size={18} /> Xem vị trí và hành trình</button>
      {activeTicket && share?.message && <p role="status">{share.message}</p>}
    </div>
    <dialog className="support-map-dialog" ref={dialog} aria-labelledby="support-map-title" onClose={() => setMapOpen(false)}>
      {mapOpen && <>
        <header><h2 id="support-map-title">Vị trí và hành trình</h2>
          <button className="button button-secondary" type="button" onClick={() => dialog.current?.close()}>Đóng bản đồ</button>
        </header>
        <RouteMap quote={route} option={mapRoute} shared={location} dark={dark} preserveView />
        <dl className="support-map-points">
          <div><dt>Điểm đón</dt><dd>{bookingAddress(route.pickup) || 'Chưa có'}</dd></div>
          <div><dt>Điểm đến</dt><dd>{bookingAddress(route.dropoff) || 'Chưa có'}</dd></div>
          {location && <div><dt>Vị trí khách đã chia sẻ</dt><dd>{time.format(new Date(location.shared_at))} · Sai số khoảng {Math.round(location.accuracy_m)} m</dd></div>}
        </dl>
        {!mapRoute && <p>Chưa có tuyến bản đồ đã lưu cho hành trình này.</p>}
        <footer><div ref={setVoiceDock} />{end}</footer>
      </>}
    </dialog>
  </>} />;
}
