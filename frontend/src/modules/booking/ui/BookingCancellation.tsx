import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react';
import { ApiError } from '@/shared/api';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { ReconciliationDialog } from '@/shared/ui/ReconciliationDialog';
import type { RideGateway, RideObject } from '../api/ride.gateway';
import { cancellationClock, cancellationTimeLeft, recordCancellationClock } from '../model/booking-cancellation-clock';
import { bookingAddress } from './BookingSnapshot';
import './booking-cancellation.css';

const action = 'gsm:min-h-11! gsm:touch-manipulation gsm:focus-visible:outline-2 gsm:focus-visible:outline-offset-2 gsm:focus-visible:outline-[var(--focus)]';
const expiredMessage = 'Đã hết thời gian hủy chuyến.';

export function BookingCancellation({ gateway, booking, onCancelled, initiallyOpen = false, refreshOnMount = false }: {
  gateway: Pick<RideGateway, 'getBooking' | 'cancelBooking'>;
  booking: RideObject; onCancelled: (booking: RideObject) => void; initiallyOpen?: boolean; refreshOnMount?: boolean;
}) {
  const id = String(booking.booking_id);
  const trigger = useRef<HTMLButtonElement>(null);
  const status = useRef<HTMLParagraphElement>(null);
  const safeAction = useRef<HTMLButtonElement>(null);
  const confirmAction = useRef<HTMLButtonElement>(null);
  const returnFocus = useCallback(() => trigger.current ?? status.current, []);
  const inFlight = useRef(false);
  const [open, setOpen] = useState(initiallyOpen);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [issue, setIssue] = useState('');
  const [closed, setClosed] = useState(false);
  const [latest, setLatest] = useState<RideObject>();
  const [reading, setReading] = useState<{ clock: NonNullable<ReturnType<typeof cancellationClock>>; seconds: number }>();
  const confirmed = booking.status === 'CONFIRMED';
  const snapshot = latest ?? booking;
  const clock = confirmed && !closed ? cancellationClock(snapshot) : undefined;
  const seconds = clock && reading?.clock === clock ? reading.seconds : null;
  const allowed = seconds !== null && seconds > 0;
  const expired = seconds === 0 && !uncertain;
  const feedback = expired ? expiredMessage : issue;
  const reportCancelled = useEffectEvent((item: RideObject) => onCancelled(item));

  useEffect(() => {
    if (!refreshOnMount || !confirmed || clock || latest || closed) return;
    let active = true;
    void gateway.getBooking(id).then(item => {
      if (!active || item.booking_id !== id) return;
      if (item.status === 'CANCELLED') { reportCancelled(item); return; }
      setLatest(cancellationClock(item) ? item : recordCancellationClock(item));
      if (!cancellationClock(item)) setIssue('Chưa xác minh được thời hạn hủy chuyến.');
    }).catch(() => { if (active) setIssue('Chưa kiểm tra được thời hạn hủy. Bác có thể xem lại trong chi tiết chuyến.'); });
    return () => { active = false; };
  }, [clock, closed, confirmed, gateway, id, latest, refreshOnMount]);

  useEffect(() => {
    if (!clock) return;
    let timer: number;
    const stop = () => {
      window.clearTimeout(timer);
      window.removeEventListener('focus', tick);
      document.removeEventListener('visibilitychange', tick);
    };
    const tick = () => {
      window.clearTimeout(timer);
      const ms = cancellationTimeLeft(clock);
      const next = Math.ceil(ms / 1000);
      setReading(previous => previous?.clock === clock && previous.seconds === next ? previous : { clock, seconds: next });
      if (ms === 0) {
        if (document.activeElement === confirmAction.current) safeAction.current?.focus();
        if (document.activeElement === trigger.current) requestAnimationFrame(() => status.current?.focus({ preventScroll: true }));
        stop();
      } else if (!document.hidden) timer = window.setTimeout(tick, ms - (next - 1) * 1000);
    };
    window.addEventListener('focus', tick);
    document.addEventListener('visibilitychange', tick);
    tick();
    return stop;
  }, [clock]);

  function apply(item: RideObject) {
    if (item.booking_id !== id) throw new Error('Booking mismatch');
    if (item.status === 'CANCELLED') {
      setOpen(false); setUncertain(false); setIssue(''); setClosed(true); onCancelled(item);
      return true;
    }
    setLatest(cancellationClock(item) ? item : recordCancellationClock(item));
    return false;
  }

  async function submit(checkOnly = false) {
    if (inFlight.current || (!checkOnly && (!clock || cancellationTimeLeft(clock) <= 0))) return;
    inFlight.current = true;
    safeAction.current?.focus({ preventScroll: true });
    setBusy(true);
    try {
      if (checkOnly) {
        if (!apply(await gateway.getBooking(id))) {
          setUncertain(false); setIssue('Chuyến vẫn còn trong lịch sử và chưa được hủy.');
        }
      } else if (!apply(await gateway.cancelBooking(id))) {
        throw new Error('Cancellation was not confirmed');
      }
    } catch (error) {
      if (!checkOnly && error instanceof ApiError && ['BOOKING_CANCELLATION_EXPIRED', 'BOOKING_NOT_CANCELLABLE'].includes(error.code ?? '')) {
        setUncertain(false); setClosed(true);
        setIssue(error.code === 'BOOKING_CANCELLATION_EXPIRED' ? expiredMessage : 'Trạng thái hiện tại của chuyến chưa cho phép hủy.');
      } else if (!checkOnly && error instanceof ApiError && [401, 403, 404].includes(error.status ?? 0)) {
        setUncertain(false); setClosed(true); setIssue('Bác không thể hủy chuyến này.');
      } else {
        try {
          if (!checkOnly && apply(await gateway.getBooking(id))) return;
        } catch { /* Offer a read-only status check if the connection is still down. */ }
        setUncertain(true); setIssue('Chưa xác định được kết quả hủy. Hãy kiểm tra trạng thái chuyến.');
      }
    } finally { inFlight.current = false; setBusy(false); }
  }

  const timer = seconds === null ? '' : `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
  return <>
    {confirmed && (allowed || uncertain) && <button ref={trigger} type="button" className={`button button-danger ${action}`} aria-label={uncertain ? undefined : 'Hủy chuyến'} onClick={() => setOpen(true)}>
      {uncertain ? 'Kiểm tra hủy chuyến' : <span className="gsm:whitespace-nowrap">Hủy chuyến · <span className="gsm:tabular-nums">{timer}</span></span>}
    </button>}
    {confirmed && !open && feedback && !uncertain && <p ref={status} role="status" tabIndex={-1}>{feedback}</p>}
    {open && confirmed && <ReconciliationDialog
      title="Hủy chuyến này?" description={busy ? 'Đang kiểm tra trạng thái chuyến…' : feedback || undefined}
      onDismiss={() => { if (!inFlight.current) setOpen(false); }} returnFocus={returnFocus}
      presentation={{ className: 'gsm-surface-dialog gsm-booking-cancellation', headerClassName: '', copyClassName: '',
        actionsClassName: 'gsm:mt-5 gsm:grid gsm:gap-4', icon: null }}>
      <dl className="gsm:m-0 gsm:grid gsm:gap-3 gsm:break-words">
        <div><dt className="gsm:font-bold">Điểm đón</dt><dd className="gsm:m-0">{bookingAddress(booking.pickup)}</dd></div>
        <div><dt className="gsm:font-bold">Điểm đến</dt><dd className="gsm:m-0">{bookingAddress(booking.dropoff)}</dd></div>
      </dl>
      {allowed && !uncertain && <p className="gsm:m-0 gsm:text-sm" aria-hidden="true">Còn <span className="gsm:tabular-nums">{timer}</span> để hủy chuyến</p>}
      <div className="gsm:grid gsm:grid-cols-[repeat(auto-fit,minmax(min(100%,8.5rem),1fr))] gsm:gap-3 gsm:border-t gsm:border-[var(--border)] gsm:pt-4">
        <button ref={safeAction} type="button" className={`button cancellation-keep ${action}`} aria-disabled={busy}
          onClick={() => { if (!inFlight.current) setOpen(false); }}>
          <DesktopIcon name={allowed || uncertain ? 'shield' : 'close'} size={18} />
          {allowed || uncertain ? 'Giữ chuyến' : 'Đóng'}
        </button>
        {uncertain ? <button type="button" className={`button button-secondary ${action}`} disabled={busy}
          onClick={() => { void submit(true); }}><DesktopIcon name="refresh" size={18} />Kiểm tra trạng thái</button> :
          <button ref={confirmAction} type="button" className={`button button-danger ${action}`} disabled={busy || !allowed}
            onClick={() => { void submit(); }}><DesktopIcon name="close" size={18} />Hủy chuyến</button>}
      </div>
    </ReconciliationDialog>}
  </>;
}
