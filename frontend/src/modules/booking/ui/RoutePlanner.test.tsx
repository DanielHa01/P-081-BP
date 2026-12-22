import { createRef } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RoutePlanner } from './RoutePlanner';

const config = vi.hoisted(() => ({ vietmapTileKey: '' }));
const created = vi.hoisted(() => ({ maps: 0 }));
vi.mock('@vietmap/vietmap-gl-js/dist/vietmap-gl.css', () => ({}));
vi.mock('@vietmap/vietmap-gl-js/dist/vietmap-gl.js', () => ({
  Map: class { constructor() { created.maps += 1; } on(event: string, handler: () => void) { if (event === 'idle') setTimeout(handler, 0); return this; } off() { return this; } queryRenderedFeatures() { return [{ source: 'vietmap-fixture' }]; } addControl() { return this; } addSource() { return this; } addLayer() { return this; } getSource() { return undefined; } resize() { return this; } fitBounds() { return this; } easeTo() { return this; } remove() {} },
  Marker: class { setLngLat() { return this; } addTo() { return this; } getElement() { return document.createElement('div'); } remove() {} },
  LngLatBounds: class { extend() { return this; } }, NavigationControl: class {},
}));
vi.mock('@/shared/config/env', () => ({ env: config }));
afterEach(() => { config.vietmapTileKey = ''; created.maps = 0; });

const candidate = (id: string, label: string, lat = 21.02, lng = 105.84) =>
  ({ candidate_id: id, label, address: { display_address: `${label}, Hà Nội`, location: { lat, lng } } });

function setup(overrides: Partial<Parameters<typeof RoutePlanner>[0]> = {}) {
  const props = {
    demo: false, headingRef: createRef<HTMLHeadingElement>(), locked: false, bookingFor: 'SELF' as const,
    onBookingFor: vi.fn(), onUseLocation: vi.fn(), onReturnToVoice: vi.fn(), category: null, onCategory: vi.fn(),
    pickup: '', dropoff: '', onChange: vi.fn(), onSearch: vi.fn(), onSwap: vi.fn(),
    pickupCandidates: [], dropoffCandidates: [], pickupId: '', dropoffId: '', onSelect: vi.fn(),
    onConfirm: vi.fn(), confirmLabel: 'Xác nhận hành trình & Xem giá', ...overrides,
  };
  const view = render(<RoutePlanner {...props} />);
  return { ...props, update: (next: Partial<Parameters<typeof RoutePlanner>[0]>) => view.rerender(<RoutePlanner {...props} {...next} />) };
}

describe('RoutePlanner (C3)', () => {
  it('searches a slot from the field or Enter, only with at least two characters', () => {
    const props = setup({ pickup: 'G' });
    expect(screen.getByRole('button', { name: 'Tìm điểm đón' })).toBeDisabled();
    fireEvent.keyDown(screen.getByLabelText('Điểm đón'), { key: 'Enter' });
    expect(props.onSearch).not.toHaveBeenCalled();
  });

  it('runs search, selection and confirmation through the controller callbacks', () => {
    const props = setup({ pickup: 'Ga Hà Nội', dropoff: 'Công viên',
      pickupCandidates: [candidate('p1', 'Ga Hà Nội'), candidate('p2', 'Ga Hà Nội, cửa phụ')],
      dropoffCandidates: [candidate('d1', 'Công viên Thống Nhất')] });
    fireEvent.click(screen.getByRole('button', { name: 'Tìm điểm đến' }));
    expect(props.onSearch).toHaveBeenCalledWith('DROPOFF');
    const pickup = screen.getByRole('combobox', { name: 'Điểm đón' });
    act(() => pickup.focus());
    expect(screen.getByRole('listbox', { name: 'Gợi ý điểm đón' })).toBeInTheDocument();
    expect(screen.queryByRole('listbox', { name: 'Gợi ý điểm đến' })).not.toBeInTheDocument();
    fireEvent.keyDown(pickup, { key: 'ArrowUp' });
    fireEvent.keyDown(pickup, { key: 'Enter' });
    expect(props.onSelect).toHaveBeenCalledWith('PICKUP', 'p2');
    expect(screen.getByRole('button', { name: /Xác nhận hành trình/ })).toBeDisabled();
  });

  it('enables confirmation once both points are chosen and shows the chosen route', () => {
    const props = setup({ pickup: 'Ga Hà Nội', pickupCandidates: [candidate('p1', 'Ga Hà Nội')], dropoffCandidates: [candidate('d1', 'Công viên Thống Nhất')],
      pickupId: 'p1', dropoffId: 'd1', pickupPoint: { label: 'Ga Hà Nội', location: { lat: 21.02, lng: 105.84 } },
      dropoffPoint: { label: 'Công viên Thống Nhất', location: { lat: 21.03, lng: 105.85 } } });
    expect(screen.getByText('Ga Hà Nội → Công viên Thống Nhất')).toBeInTheDocument();
    fireEvent.change(screen.getByRole('combobox', { name: 'Điểm đón' }), { target: { value: 'Ga Hà' } });
    expect(props.onChange).toHaveBeenCalledWith('PICKUP', 'Ga Hà');
    fireEvent.click(screen.getByRole('button', { name: 'Quay lại trợ lý giọng nói' }));
    expect(props.onReturnToVoice).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole('button', { name: /Xác nhận hành trình/ }));
    expect(props.onConfirm).toHaveBeenCalledTimes(1);
  });

  it('locks every write control while a request is pending', () => {
    setup({ locked: true, pickup: 'Ga Hà Nội', pickupCandidates: [candidate('p1', 'Ga Hà Nội')], pickupId: 'p1', dropoffId: 'd1' });
    expect(screen.getByLabelText('Điểm đón')).toHaveAttribute('readonly');
    expect(screen.queryByRole('option', { name: 'Ga Hà Nội' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Đặt hộ' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Dùng vị trí hiện tại' })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Xác nhận hành trình/ })).toBeDisabled();
  });

  it('marks rider and vehicle preference as pressed toggles', () => {
    const props = setup({ bookingFor: 'OTHER', category: 'CAR', onUseLocation: undefined });
    expect(screen.getByRole('button', { name: 'Đặt hộ' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.queryByRole('button', { name: 'Dùng vị trí hiện tại' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Ô tô' }));
    expect(props.onCategory).toHaveBeenCalledWith('CAR');
    fireEvent.click(screen.getByRole('button', { name: 'Xe máy' }));
    expect(props.onCategory).toHaveBeenCalledWith('MOTORBIKE');
  });

  it('keeps an illustrated base map when the VietMap key is missing', () => {
    setup();
    expect(screen.getByRole('group', { name: /Bản đồ minh họa/ })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Bản đồ VietMap chưa được cấu hình');
  });

  it('mounts VietMap as the base layer before any address is chosen when a token is configured', async () => {
    config.vietmapTileKey = 'pk.test';
    setup();
    expect(await screen.findByRole('region', { name: 'Bản đồ VietMap' })).toBeInTheDocument();
    await vi.waitFor(() => expect(created.maps).toBe(1));
    expect(screen.queryByRole('group', { name: /Bản đồ minh họa/ })).toBeNull();
  });

  it('aborts the old suggestion after a replacement query and closes on Escape', async () => {
    vi.useFakeTimers();
    try {
      const requests: { signal: AbortSignal; resolve: (items: { label: string; place_ref: string }[]) => void }[] = [];
      const previewAddress = vi.fn<NonNullable<Parameters<typeof RoutePlanner>[0]['previewAddress']>>(
        (_id, _slot, _query, _revision, signal) => new Promise((resolve) => requests.push({ signal, resolve })),
      );
      const props = setup({ pickup: 'Ga Hà Nội', callId: 'call', previewAddress });
      const input = screen.getByRole('combobox', { name: 'Điểm đón' });
      fireEvent.focus(input);
      await act(() => vi.advanceTimersByTimeAsync(349));
      expect(previewAddress).not.toHaveBeenCalled();
      await act(() => vi.advanceTimersByTimeAsync(1));
      expect(previewAddress).toHaveBeenCalledOnce();
      fireEvent.change(input, { target: { value: 'Ga mới' } });
      props.update({ pickup: 'Ga mới' });
      await act(() => vi.advanceTimersByTimeAsync(350));
      expect(previewAddress).toHaveBeenCalledTimes(2);
      expect(requests[0].signal.aborted).toBe(true);
      await act(async () => requests[0].resolve([{ label: 'Kết quả cũ', place_ref: 'old' }]));
      await act(async () => requests[1].resolve([{ label: 'Kết quả mới', place_ref: 'new' }]));
      expect(screen.queryByRole('option', { name: 'Kết quả cũ' })).not.toBeInTheDocument();
      expect(screen.getByRole('option', { name: 'Kết quả mới' })).toBeInTheDocument();
      fireEvent.keyDown(input, { key: 'Escape' });
      expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
      expect(props.onSelect).not.toHaveBeenCalled();
    } finally { vi.useRealTimers(); }
  });
});
