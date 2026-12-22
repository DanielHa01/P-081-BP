import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { operatorNavigation, useSupportGateway, type SupportObject } from '@/modules/handoff';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { OperatorNotes } from './OperatorNotes';

type ReadMode = 'refresh' | 'more';
type AssignmentList = { items: SupportObject[]; cursor?: string; pages: number };

export function OperatorAssignments({ view }: { view: 'assigned' | 'history' }) {
  const gateway = useSupportGateway();
  const [list, setList] = useState<AssignmentList>();
  const [busy, setBusy] = useState<ReadMode | null>('refresh');
  const [error, setError] = useState<ReadMode>();
  const [selected, setSelected] = useState<string>();
  const request = useRef<symbol | null>(null);
  const history = view === 'history';
  const status = history ? 'RESOLVED' : 'CLAIMED';
  const { label, icon } = operatorNavigation[view];
  const canRead = !!gateway.assignments;

  async function read(mode: ReadMode, previous: AssignmentList | null = list ?? null) {
    if (!gateway.assignments || request.current || (mode === 'more' && !previous?.cursor)) return;
    const token = Symbol();
    request.current = token;
    setBusy(mode);
    setError(undefined);

    const append = mode === 'more';
    const items = new Map((append ? previous?.items ?? [] : []).map(item => [item.handoff_request_id, item]));
    let cursor = append ? previous?.cursor : undefined;
    let pages = append ? previous?.pages ?? 0 : 0;
    const pagesToRead = append ? 1 : previous?.pages ?? 1;

    try {
      // Follow the fresh cursor chain to preserve loaded pages without reusing stale cursors.
      for (let index = 0; index < pagesToRead; index++) {
        const page = await gateway.assignments(status, cursor);
        if (request.current !== token) return;
        for (const item of page.items as SupportObject[]) items.set(item.handoff_request_id, item);
        pages++;
        cursor = typeof page.next_cursor === 'string' && page.next_cursor !== cursor ? page.next_cursor : undefined;
        if (!cursor) break;
      }
      setList({ items: [...items.values()], cursor, pages });
      setSelected(current => current && items.has(current) ? current : undefined);
    } catch {
      if (request.current === token) setError(mode);
    } finally {
      if (request.current === token) {
        request.current = null;
        setBusy(null);
      }
    }
  }

  const startRead = useEffectEvent(() => {
    setList(undefined);
    setSelected(undefined);
    setError(undefined);
    if (canRead) void read('refresh', null);
    else setBusy(null);
  });
  useEffect(() => {
    startRead();
    return () => { request.current = null; };
  }, [gateway, status]);

  const errorTitle = history ? 'Chưa tải được lịch sử hỗ trợ' : 'Chưa tải được danh sách cuộc gọi';
  const hasItems = !!list?.items.length;

  return <section className="panel operator-assignments" aria-labelledby="operator-assignments-title">
    <header className="operator-assignments-header">
      <h1 id="operator-assignments-title">{label}</h1>
      <button type="button" className="button button-secondary assignment-refresh"
        aria-label={`Làm mới ${label.toLocaleLowerCase('vi-VN')}`}
        aria-disabled={!!busy || !canRead} onClick={() => { void read('refresh'); }}>
        <span className={busy === 'refresh' && canRead ? 'assignment-refreshing' : undefined}><DesktopIcon name="refresh" size={17} /></span>
        {busy === 'refresh' && canRead ? 'Đang tải…' : 'Làm mới'}
      </button>
    </header>

    {!canRead ? <p className="operator-assignment-state" role="status">Cần kết nối backend để xem ca của nhân viên.</p> : <>
      {error && <div className={hasItems ? 'operator-assignment-error' : 'operator-assignment-state'}>
        <div role="alert"><h2>{errorTitle}</h2><p>Vui lòng thử lại.</p></div>
        <button type="button" className="button button-secondary" onClick={() => { void read(error); }}>Thử lại</button>
      </div>}
      {!list && !error && <p className="operator-assignment-state" role="status">Đang tải danh sách…</p>}
      {list && !hasItems && !error && <div className="operator-assignment-state">
        <span className="assignment-state-icon"><DesktopIcon name={icon} size={26} /></span>
        <h2>{history ? 'Chưa có lịch sử hỗ trợ' : 'Bạn chưa có cuộc gọi nào đang phụ trách'}</h2>
        <p>{history
          ? 'Các yêu cầu bạn đã xử lý sẽ xuất hiện tại đây để tra cứu lại.'
          : 'Khi bạn tiếp nhận yêu cầu từ Hàng chờ hỗ trợ, thông tin và công cụ hỗ trợ sẽ xuất hiện tại đây.'}</p>
        {!history && <Link className="button button-primary" to={operatorNavigation.queue.to}>Xem hàng chờ hỗ trợ</Link>}
      </div>}
      {hasItems && <ul aria-busy={!!busy}>{list?.items.map(item => {
        const id = String(item.handoff_request_id);
        const datetime = String(history ? item.resolved_at : item.claimed_at);
        return <li key={id}>
          <strong>#{id.slice(0, 8)}</strong>
          <time dateTime={datetime}>{new Date(datetime).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}</time>
          {history ? <button type="button" className="button button-secondary" aria-expanded={selected === id}
            onClick={() => setSelected(selected === id ? undefined : id)}>Xem ghi chú</button>
            : <Link className="button button-secondary" to={'/operator/calls/' + encodeURIComponent(id)}>Mở ca</Link>}
          {history && selected === id && <OperatorNotes key={id} handoffId={id} readOnly />}
        </li>;
      })}</ul>}
      {list?.cursor && <button type="button" aria-disabled={!!busy} className="button button-secondary assignment-more"
        onClick={() => { void read('more'); }}>{busy === 'more' ? 'Đang tải…' : 'Tải thêm ca'}</button>}
    </>}
  </section>;
}
