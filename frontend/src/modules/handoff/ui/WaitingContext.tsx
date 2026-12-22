import { useEffect, useRef, useState, type ReactNode } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' ? value as Record<string, unknown> : {};
}

function address(value: unknown) {
  const text = record(value).display_address;
  return typeof text === 'string' ? text : '';
}

export function displayHandoffSummary(value: unknown) {
  if (typeof value !== 'string') return '';
  return value === 'Customer requested assistance.' ? 'Khách đã yêu cầu gặp nhân viên hỗ trợ.' : value;
}

/** H1 · cột trái: ngữ cảnh đã gửi cho nhân viên, chỉ từ `HandoffContext` do server trả về. */
export function WaitingContext({ context, assisted, actions, fare, trip, receipt, syncMessage, onUpdate }: {
  context: unknown; assisted?: boolean; actions?: ReactNode; fare?: string; trip?: string; receipt?: string; syncMessage?: string; onUpdate?: (message: string) => void;
}) {
  const data = record(context);
  const route = record(data.route);
  const confirmed = route.confirmed === true && (!assisted || !!data.booking_id ||
    (typeof data.operator_route_consent_revision === 'number' && data.operator_route_consent_revision === data.context_revision));
  const pickup = address(route.pickup);
  const dropoff = address(route.dropoff);
  const summary = displayHandoffSummary(data.summary_redacted);
  const rider = data.booking_for === 'OTHER' ? 'Đặt hộ' : data.booking_for === 'SELF' ? 'Đặt cho mình' : 'Chưa có';
  const quote = fare || (typeof data.quote_id === 'string' ? 'Đã có báo giá' : 'Chưa có báo giá');
  const missing = Array.isArray(data.missing_slots) ? data.missing_slots : [];
  const pickupKey = JSON.stringify(route.pickup ?? null);
  const dropoffKey = JSON.stringify(route.dropoff ?? null);
  const previous = useRef({ pickup: pickupKey, dropoff: dropoffKey });
  const [updates, setUpdates] = useState<string[]>([]);
  useEffect(() => {
    const slots = [previous.current.pickup !== pickupKey ? 'pickup' : '', previous.current.dropoff !== dropoffKey ? 'dropoff' : ''].filter(Boolean);
    previous.current = { pickup: pickupKey, dropoff: dropoffKey };
    if (!slots.length) return;
    const task = window.setTimeout(() => {
      setUpdates(slots);
      onUpdate?.(slots.length > 1 ? 'Thông tin hành trình vừa được cập nhật'
        : slots[0] === 'pickup' ? 'Điểm đón vừa được cập nhật' : 'Điểm đến vừa được cập nhật');
    }, 0);
    const timer = window.setTimeout(() => setUpdates([]), 1600);
    return () => { window.clearTimeout(task); window.clearTimeout(timer); };
  }, [pickupKey, dropoffKey, onUpdate]);
  return <div className="waiting-intro human-wait-context urban-map-card">
    <header className="support-context-heading">
      <span><DesktopIcon name="headset" size={19} /> Hỗ trợ trực tiếp</span>
      <h2>Thông tin hỗ trợ</h2>
    </header>
    <section className="context-transfer-card" aria-labelledby="context-transfer-title">
      <h2 id="context-transfer-title">{assisted ? 'Thông tin hành trình' : 'Ngữ cảnh cuộc gọi'}</h2>
      {receipt && <p className="support-booking-receipt" role="status"><strong>{receipt}</strong></p>}
      {assisted && !data.booking_id && <p className="context-summary">Bác xác nhận hành trình và giá bằng lời nói. Nhân viên sẽ đặt xe cho bác.</p>}
      {!assisted && <p className="context-summary">{summary === 'Khách cần hỗ trợ xác nhận điểm đón.'
        ? <>Khách cần hỗ trợ <strong>xác nhận điểm đón</strong>.</>
        : summary || 'Chưa có tóm tắt từ hệ thống.'}</p>}
      {Object.keys(data).length > 0 && <details className="context-details" open>
        <summary><span className="disclosure-label">Chi tiết hành trình</span></summary>
        <dl className="support-route-points">
          {([['pickup', 'Điểm đón', pickup], ['dropoff', 'Điểm đến', dropoff]] as const).map(([key, name, value]) =>
            <div key={key} data-present={!!value}>
              <dt>{name}</dt>
              <dd data-updated={updates.includes(key)}>{value || 'Chưa có'}</dd>
              {value && !confirmed && <small>Chờ xác nhận</small>}
              {!value && (Object.hasOwn(route, key) || missing.includes(key.toUpperCase())) && <small className="support-missing-slots"><DesktopIcon name="pin" size={12} /> Cần bổ sung {name.toLowerCase()}</small>}
            </div>)}
        </dl>
        <dl className="support-context-facts">
          <div><dt>Người đi</dt><dd>{rider}</dd></div>
          <div><dt>Báo giá</dt><dd>{quote}</dd>
            {missing.includes('SERVICE_SELECTION') && !data.selected_option_id && <small className="support-missing-slots">Cần chọn loại xe</small>}
            {missing.includes('CUSTOMER_CONFIRMATION') && !data.booking_id && <small className="support-missing-slots">{assisted ? 'Chờ bác đồng ý qua cuộc gọi' : 'Chờ khách xác nhận'}</small>}
          </div>
        </dl>
        {trip && <p className="context-summary">{trip}</p>}
      </details>}
    </section>
    {actions}
    {syncMessage && <p className="context-summary" role="status">{syncMessage}</p>}
    <p className="wait-privacy-note"><DesktopIcon name="shield" size={17} />Thông tin phiên chỉ được chia sẻ trong phạm vi hỗ trợ.</p>
  </div>;
}
