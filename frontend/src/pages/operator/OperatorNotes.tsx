import { useEffect, useRef, useState } from 'react';
import { ApiError } from '@/shared/api';
import { useSupportGateway } from '@/modules/handoff';
import './operator-notes.css';

type Note = { note_id: string; body: string; created_at: string };

export function OperatorNotes({ handoffId, readOnly = false }: { handoffId: string; readOnly?: boolean }) {
  const gateway = useSupportGateway();
  const { notes, saveNote } = gateway;
  const [items, setItems] = useState<Note[]>([]);
  const [cursor, setCursor] = useState<string>();
  const [draft, setDraft] = useState('');
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [accessible, setAccessible] = useState(false);
  const [version, setVersion] = useState(0);
  const busy = useRef(false);
  const pending = useRef<{ note_id: string; body: string } | null>(null);
  const active = useRef(false);

  useEffect(() => {
    let current = true;
    active.current = true;
    if (notes) void notes(handoffId).then(page => {
      if (!current) return;
      setItems(page.items as Note[]);
      setAccessible(true);
      setCursor(typeof page.next_cursor === 'string' ? page.next_cursor : undefined);
      setError('');
    }).catch(() => {
      if (!current) return;
      setAccessible(false);
      setItems([]);
      setCursor(undefined);
      setError('Không thể tải ghi chú.');
    }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; active.current = false; };
  }, [notes, handoffId, version]);

  async function more() {
    if (!notes || !cursor || busy.current) return;
    busy.current = true; setLoading(true);
    try {
      const page = await notes(handoffId, cursor);
      if (!active.current) return;
      setItems(previous => [...previous, ...(page.items as Note[]).filter(note => !previous.some(old => old.note_id === note.note_id))]);
      setCursor(typeof page.next_cursor === 'string' ? page.next_cursor : undefined);
      setError('');
    } catch (failure) {
      if (!active.current) return;
      if (failure instanceof ApiError && [401, 403, 404].includes(failure.status ?? 0)) {
        setAccessible(false); setItems([]); setCursor(undefined); setDraft('');
      }
      setError('Không thể tải thêm ghi chú.');
    }
    finally { busy.current = false; if (active.current) setLoading(false); }
  }

  async function save() {
    const body = draft.trim();
    if (!saveNote || readOnly || !accessible || !body || busy.current) return;
    busy.current = true; setSaving(true); setError(''); setFeedback('');
    const note = pending.current ?? { note_id: crypto.randomUUID(), body };
    pending.current = note;
    try {
      const result = await saveNote(handoffId, note);
      if (!active.current) return;
      if (result.note_id !== note.note_id) throw new Error('Note mismatch');
      setItems(previous => [result as Note, ...previous.filter(item => item.note_id !== note.note_id)]);
      pending.current = null;
      setDraft('');
      setFeedback('Đã lưu ghi chú.');
    } catch (failure) {
      if (!active.current) return;
      const rejected = failure instanceof ApiError && [401, 403, 404, 409, 422].includes(failure.status ?? 0);
      if (rejected) pending.current = null;
      if (failure instanceof ApiError && [401, 403, 404].includes(failure.status ?? 0)) {
        setAccessible(false); setItems([]); setCursor(undefined); setDraft('');
      }
      setError(rejected ? 'Không thể lưu ghi chú cho ca này.' : 'Chưa xác định kết quả lưu. Bấm lưu lại để kiểm tra cùng ghi chú.');
    } finally { busy.current = false; if (active.current) setSaving(false); }
  }

  if (!notes) return null;
  return <section className="operator-notes" aria-label="Ghi chú nội bộ">
    <h2>Ghi chú nội bộ</h2>
    {loading && <p role="status">Đang tải ghi chú…</p>}
    {error && <p role="alert">{error}</p>}
    {!loading && error && !pending.current && <button type="button" className="button button-secondary" onClick={() => {
      setLoading(true); setVersion(value => value + 1);
    }}>Tải lại ghi chú</button>}
    {items.length > 0 && <ul>{items.map(note => <li key={note.note_id}>
      <p>{note.body}</p><time dateTime={note.created_at}>{new Date(note.created_at).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}</time>
    </li>)}</ul>}
    {cursor && <button type="button" className="button button-secondary" disabled={loading || saving} onClick={() => { void more(); }}>Tải thêm ghi chú</button>}
    {!readOnly && accessible && <form onSubmit={event => { event.preventDefault(); void save(); }}>
      <label>Thêm ghi chú nội bộ<textarea value={draft} maxLength={500} rows={3} readOnly={saving || !!pending.current}
        onChange={event => setDraft(event.target.value)} /></label>
      <button className="button button-secondary" disabled={saving || loading || !draft.trim()}>{saving ? 'Đang lưu…' : 'Lưu ghi chú'}</button>
    </form>}
    {feedback && <p role="status">{feedback}</p>}
  </section>;
}
