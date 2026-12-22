import { useEffect, useRef, useState, type ReactNode } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';

const messages: Record<string, [string, string]> = {
  WAITING: ['Đang chờ nhân viên hỗ trợ', 'Yêu cầu của bác đã được gửi.'],
  CANCELLED: ['Đã quay lại trợ lý', 'Đã rút yêu cầu hỗ trợ.'],
  RESOLVED: ['Hỗ trợ đã kết thúc', 'Yêu cầu hỗ trợ đã kết thúc.'],
};
function CallDuration({ startedAt, endedAt }: { startedAt: number; endedAt?: number }) {
  const [tick, setTick] = useState(Date.now);
  useEffect(() => {
    if (endedAt !== undefined) return;
    const timer = window.setInterval(() => setTick(Date.now()), 250);
    return () => window.clearInterval(timer);
  }, [endedAt]);
  const seconds = Math.max(0, Math.floor(((endedAt ?? tick) - startedAt) / 1000));
  const hours = Math.floor(seconds / 3600);
  const digits = (n: number) => String(n).padStart(2, '0');
  return <span className="support-call-duration" aria-label="Thời lượng cuộc gọi">
    {hours > 0 && `${digits(hours)}:`}{digits(Math.floor(seconds / 60) % 60)}:{digits(seconds % 60)}
  </span>;
}

export function CustomerHandoff({ status, error, canRetry, voiceConfigured, contextSent, queuePosition, estimatedWaitSeconds, withdrawing = false, refreshing = false, onWithdraw, onRefresh, onRetry, conversation }: {
  status: string;
  error: string;
  canRetry: boolean;
  voiceConfigured: boolean;
  contextSent: boolean;
  queuePosition?: number;
  estimatedWaitSeconds?: number;
  withdrawing?: boolean;
  refreshing?: boolean;
  onWithdraw: () => void;
  onRefresh: () => void;
  onRetry: () => void;
  conversation?: {
    state: 'invited' | 'declined' | 'connecting' | 'reconnecting' | 'connected' | 'idle' | 'interrupted';
    startedAt?: number;
    endedAt?: number;
    controls: ReactNode;
    end: ReactNode;
    onInvitation: () => void;
    invitationStatus?: 'PENDING' | 'ACCEPTED' | 'DECLINED';
    onConnect?: () => void;
  };
}): ReactNode {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const previous = useRef(status);
  useEffect(() => {
    if (previous.current === 'WAITING' && ['CLAIMED', 'CANCELLED', 'RESOLVED'].includes(status)) {
      const heading = headingRef.current;
      if (document.activeElement === document.body || heading?.closest('.handoff-stage')?.contains(document.activeElement)) {
        heading?.focus({ preventScroll: true });
      }
    }
    previous.current = status;
  }, [status]);
  const conversationState = conversation?.state ?? 'invited';
  const claimedMessages = {
    invited: ['Nhân viên đã tiếp nhận', conversation?.invitationStatus === 'PENDING' ? 'Nhân viên đang liên hệ. Bác có thể trả lời khi sẵn sàng.'
      : conversation?.invitationStatus === 'ACCEPTED' ? 'Bác đã chấp nhận lời mời.' : 'Yêu cầu hỗ trợ đã được tiếp nhận.'],
    declined: ['Nhân viên đã tiếp nhận', 'Bác đã từ chối cuộc gọi thoại. Yêu cầu hỗ trợ vẫn còn.'],
    connecting: ['Đang kết nối với nhân viên', 'Bác có thể cần cấp quyền microphone trên trình duyệt.'],
    reconnecting: ['Đang kết nối lại cuộc gọi', ''],
    connected: ['Đã kết nối kênh thoại hỗ trợ', ''],
    idle: ['Nhân viên đã tiếp nhận', 'Bật microphone để tiếp tục cuộc gọi hỗ trợ.'],
    interrupted: ['Thoại đang gián đoạn', 'Bác có thể thử kết nối lại trong khung cuộc gọi.'],
  };
  const claimed = status === 'CLAIMED';
  const [heading, message] = claimed
    ? voiceConfigured ? claimedMessages[conversationState] : ['Nhân viên đã tiếp nhận', 'Âm thanh với nhân viên chưa sẵn sàng.']
    : messages[status] ?? ['Đang kiểm tra hỗ trợ', 'Đang kiểm tra yêu cầu hỗ trợ.'];
  const waiting = status === 'WAITING';
  const done = status === 'CANCELLED' || status === 'RESOLVED';
  const inConversation = claimed && ['connecting', 'reconnecting', 'connected', 'interrupted', 'idle'].includes(conversationState);
  return <section className="panel handoff-stage calm-wait-card" data-status={status}
    data-conversation-state={inConversation ? conversationState : undefined} aria-labelledby="handoff-stage-heading">
    <header className={inConversation ? 'handoff-conversation-heading' : 'handoff-card-heading'}>
      {!inConversation && <span className="handoff-card-icon" aria-hidden="true"><DesktopIcon name={done ? 'check' : 'headset'} size={25} /></span>}
      <div>
        {!inConversation && <span className="handoff-card-kicker">Hỗ trợ trực tiếp</span>}
        <h2 id="handoff-stage-heading" ref={headingRef} tabIndex={-1} aria-live={inConversation ? 'polite' : undefined}>{heading}</h2>
        {inConversation && <p className="support-staff-name">Nhân viên hỗ trợ GSM-08</p>}
        {!inConversation && <p role="status">{message}</p>}
      </div>
      {conversation?.startedAt !== undefined && (inConversation || done) && <CallDuration startedAt={conversation.startedAt} endedAt={conversation.endedAt} />}
    </header>
    {waiting && <>
      <dl className="handoff-queue-info">
        <div><dt>Vị trí hàng chờ</dt><dd>{queuePosition === undefined ? 'Chưa có thông tin' : `Số ${queuePosition}`}</dd></div>
        <div><dt>Thời gian chờ tham khảo</dt><dd>{estimatedWaitSeconds === undefined ? 'Chưa có thông tin' : <>
          {estimatedWaitSeconds < 60 ? 'Dưới 1 phút' : `Khoảng ${Math.round(estimatedWaitSeconds / 60)} phút`}
          <br /><small>Dựa trên các ca cùng lý do trong 30 ngày qua.</small>
        </>}</dd></div>
      </dl>
      {contextSent && <ul className="handoff-meta"><li><DesktopIcon name="check" size={18} />Ngữ cảnh đã gửi</li></ul>}
    </>}
    {claimed && conversation?.controls}
    <div className={`handoff-actions${inConversation ? ' handoff-conversation-actions' : ''}`}>
      {waiting && <button className="button button-secondary withdraw-support-button" disabled={withdrawing} aria-busy={withdrawing} onClick={onWithdraw}>
        {withdrawing ? 'Đang rút yêu cầu…' : 'Rút yêu cầu hỗ trợ'}
      </button>}
      {claimed && conversation?.invitationStatus === 'PENDING' && voiceConfigured && <button type="button" className="button button-primary" onClick={conversation.onInvitation}>
        Xem lời mời
      </button>}
      {claimed && conversation?.invitationStatus === 'ACCEPTED' && conversationState === 'invited' && voiceConfigured &&
        <button type="button" className="button button-primary" onClick={conversation.onConnect}>Kết nối cuộc gọi hỗ trợ</button>}
      {!inConversation && <button className={`button ${claimed ? 'button-secondary' : 'button-primary'} handoff-refresh`} aria-label="Cập nhật trạng thái" disabled={refreshing || withdrawing} aria-busy={refreshing} onClick={onRefresh}>
        {refreshing ? 'Đang cập nhật…' : 'Cập nhật trạng thái'}
      </button>}
      {waiting && <small className="withdraw-help">Rút yêu cầu để quay lại trợ lý đặt xe.</small>}
      {inConversation && conversation?.end}
    </div>
    {canRetry && <button className="button button-secondary" onClick={onRetry}>Gửi lại yêu cầu hỗ trợ</button>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
