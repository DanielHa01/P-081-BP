import { useEffect, useId, useState, type Ref } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import type { AddressSlot, AddressSuggestion, RideGateway } from '../api/ride.gateway';
import type { Candidate } from '../model/useBookingController';
import { addressChoiceLabels, displayAddress, displayAddressLabel } from '@/shared/lib/address-display';
import './route-planner.css';

type Suggestions = { key: string; revision: number; items: AddressSuggestion[]; failed: boolean };

import { AddressChoiceLabel } from './AddressChoiceLabel';

export function AddressField({ slot, value, chosen, candidates, locked, editable, descriptionId, invalid, callId, revision, previewAddress, onChange, onSearch, onSelect, inputRef, streetSearch }: {
  slot: AddressSlot; value: string; chosen: boolean; candidates: Candidate[]; locked: boolean; editable: boolean;
  descriptionId?: string; invalid?: boolean; callId: string; revision: number; previewAddress?: RideGateway['previewAddress'];
  onChange: (slot: AddressSlot, value: string) => void; onSearch: (slot: AddressSlot, choice?: AddressSuggestion, suggestionRevision?: number) => void;
  streetSearch?: boolean;
  inputRef?: Ref<HTMLInputElement>;
  onSelect: (slot: AddressSlot, id: string) => void;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [result, setResult] = useState<Suggestions | null>(null);
  const query = value.trim();
  const name = slot === 'PICKUP' ? 'Điểm đón' : 'Điểm đến';
  const queryKey = !locked && !chosen && !candidates.length && callId && previewAddress && query.length >= 2
    ? JSON.stringify(streetSearch ? [callId, query] : [callId, query, revision]) : '';
  const searchKey = open ? queryKey : '';
  useEffect(() => {
    if (!searchKey || !previewAddress) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void previewAddress(callId, slot, query, revision, controller.signal, streetSearch).then((items) => {
        if (!controller.signal.aborted) setResult({ key: searchKey, revision, items, failed: false });
      }).catch(() => {
        if (!controller.signal.aborted) setResult({ key: searchKey, revision, items: [], failed: true });
      });
    }, 350);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [callId, previewAddress, query, revision, searchKey, slot, streetSearch]);
  const current = result?.key === queryKey ? result : null;
  const suggestions = current?.items ?? [];
  const labels = addressChoiceLabels(candidates.length ? candidates : suggestions);
  const entries = candidates.length
    ? candidates.map((item, index) => {
      const address = displayAddress(item.address, '');
      const detail = address && address !== displayAddressLabel(item.label) ? address : undefined;
      return { key: item.candidate_id, label: labels[index], detail, suggestion: undefined };
    })
    : suggestions.map((item, index) => ({ key: item.place_ref, label: labels[index], detail: undefined, suggestion: item }));
  const expanded = open && !locked && !chosen && entries.length > 0;
  useEffect(() => {
    if (expanded && active >= 0) document.getElementById(id + '-' + active)?.scrollIntoView?.({ block: 'nearest' });
  }, [expanded, active, id]);
  function select(index: number) {
    const item = entries[index];
    if (!item) return;
    setActive(-1);
    if (!item.suggestion) {
      if (!streetSearch) setOpen(false);
      onSelect(slot, item.key);
    } else onSearch(slot, item.suggestion, current?.revision);
  }
  const street = streetSearch && !chosen && query.replace(/^(?:số\s+)?\d+[\p{L}\d]*(?:\s*[/-]\s*\d+[\p{L}\d]*)*\s+/iu, '');
  return <>
    <div className="planner-input">
      <input ref={inputRef} className="planner-text" role="combobox" aria-label={name} aria-autocomplete="list" aria-expanded={expanded}
        aria-describedby={descriptionId} aria-invalid={invalid || undefined}
        aria-controls={expanded ? id : undefined} aria-activedescendant={expanded && active >= 0 && active < entries.length ? id + '-' + active : undefined}
        value={chosen ? displayAddressLabel(value) : value} readOnly={!editable} autoComplete="off" maxLength={250}
        onFocus={() => { setOpen(true); setActive(-1); }} onBlur={() => setOpen(false)}
        onChange={(event) => { setOpen(true); setActive(-1); setResult(null); onChange(slot, event.target.value); }}
        onKeyDown={(event) => {
          if (event.nativeEvent.isComposing || locked) return;
          if (event.key === 'Escape' && open) { event.preventDefault(); setOpen(false); setActive(-1); }
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            if (chosen || (!entries.length && !queryKey)) return;
            event.preventDefault(); setOpen(true);
            setActive((index) => !entries.length ? -1 : event.key === 'ArrowDown' ? (index + 1) % entries.length : index <= 0 ? entries.length - 1 : index - 1);
          }
          if (event.key === 'Enter' && !chosen) {
            if (!expanded && query.length < 2) return;
            event.preventDefault();
            if (expanded && active >= 0) select(active);
            else { setOpen(true); onSearch(slot); }
          }
        }} />
      {chosen ? <span className="planner-input-check" title={name + ' đã chọn'}><DesktopIcon name="check" size={18} /></span>
        : <button type="button" aria-label={'Tìm ' + name.toLowerCase()} disabled={locked || query.length < 2}
          onClick={(event) => { event.currentTarget.parentElement?.querySelector('input')?.focus(); onSearch(slot); }}><DesktopIcon name="search" size={16} /></button>}
      {value && <button type="button" aria-label={'Xóa ' + name.toLowerCase()} disabled={!editable}
        onClick={(event) => { event.currentTarget.parentElement?.querySelector('input')?.focus(); onChange(slot, ''); }}>×</button>}
    </div>
    {expanded && <ul id={id} role="listbox" aria-label={'Gợi ý ' + name.toLowerCase()} className="planner-address-options movie-disclosure">
      {entries.map((item, index) => <li role="option" key={item.key} id={id + '-' + index} aria-selected={index === active}
        className="planner-suggestion" onPointerDown={(event) => event.preventDefault()} onClick={() => select(index)}>
        <span aria-hidden="true"><DesktopIcon name="pin" size={18} /></span><div className="planner-option-label"><strong><AddressChoiceLabel label={item.label} alternatives={labels} /></strong>{item.detail && <small>{item.detail}</small>}</div>
      </li>)}
    </ul>}
    {open && searchKey && !expanded && !invalid && <p className="planner-field-status" role="status">
      {!current ? 'Đang tìm địa chỉ…' : current.failed ? 'Chưa tải được gợi ý. Bấm Tìm để thử lại.'
        : street && street !== query ? 'Chưa tìm được kết quả khớp số nhà. Bạn có thể thêm phường, xã hoặc tỉnh, thành phố.'
          : 'Chưa tìm thấy địa chỉ phù hợp.'}
    </p>}
    {street && street !== query && (invalid || (current && !current.failed && !entries.length)) &&
      <button type="button" className="button button-secondary gsm:min-h-11 gsm:justify-self-start gsm:text-sm" disabled={locked}
        onPointerDown={(event) => { if (event.button === 0) event.preventDefault(); }}
        onClick={(event) => {
          event.currentTarget.closest('.planner-field')?.querySelector<HTMLInputElement>('input')?.focus();
          setResult(null); setActive(-1); setOpen(true); onChange(slot, street);
        }}>Tìm theo tên đường</button>}
  </>;
}
