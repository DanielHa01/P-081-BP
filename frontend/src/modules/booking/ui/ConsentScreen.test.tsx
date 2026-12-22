import { createRef } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ConsentScreen } from './ConsentScreen';
import type { ServiceOption } from '../model/service-option';

vi.mock('@/shared/config/env', () => ({ env: { vietmapTileKey: '' } }));
const option: ServiceOption = { option_id: 'car', service_name: 'Xanh Car', fare_vnd: 54500, fare_basis: 'PROJECT_DEMO', eta_s: 240, vehicle_ready: true,
  vehicle_category: 'CAR', route: { provider: 'VIETMAP', travel_mode: 'DRIVE', distance_m: 5000, duration_s: 720 } };

function setup(overrides: Partial<Parameters<typeof ConsentScreen>[0]> = {}) {
  const props = {
    demo: false, headingRef: createRef<HTMLHeadingElement>(), bookingFor: 'SELF' as const,
    pickup: { label: 'Ga Hà Nội', location: null }, dropoff: { label: 'Công viên Thống Nhất', location: null }, option,
    summaryText: 'Ga Hà Nội → Công viên Thống Nhất, Xanh Car, 54.500 đồng. Bác xác nhận đặt xe?', amount: 54500, fareBasis: 'PROJECT_DEMO',
    remaining: 240, presented: true, canBook: true, onBook: vi.fn(), canRefresh: true, onRefresh: vi.fn(),
    changeLocked: false, onChangeOption: vi.fn(), canRetryPresentation: true, onRetryPresentation: vi.fn(), ...overrides,
  };
  render(<ConsentScreen {...props} />);
  return props;
}

describe('ConsentScreen (C5)', () => {
  it('renders the server summary verbatim with route, rider, vehicle and total', () => {
    setup({ bookingFor: 'OTHER' });
    expect(screen.getByRole('heading', { name: 'Bác xác nhận đặt chuyến này?' })).toBeInTheDocument();
    expect(screen.getByText('Ga Hà Nội → Công viên Thống Nhất, Xanh Car, 54.500 đồng. Bác xác nhận đặt xe?')).toBeInTheDocument();
    expect(screen.getByText('Đặt hộ người khác')).toBeInTheDocument();
    expect(screen.getByText('Xanh Car')).toBeInTheDocument();
    expect(screen.getByText('5 km')).toBeInTheDocument();
    expect(screen.getByText('54.500 đ')).toBeInTheDocument();
    expect(screen.queryByText('Giá dự án mô phỏng')).not.toBeInTheDocument();
    expect(screen.getByText('Giữ giá 04:00')).toBeInTheDocument();
  });

  it('books only through the enabled confirm button', () => {
    const props = setup();
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận đặt xe' }));
    expect(props.onBook).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole('button', { name: 'Đổi loại xe' }));
    expect(props.onChangeOption).toHaveBeenCalledTimes(1);
  });

  it('keeps booking locked until the presentation is recorded and offers a retry', () => {
    const props = setup({ presented: false, canBook: false });
    expect(screen.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Thử lại xác nhận thông tin' }));
    expect(props.onRetryPresentation).toHaveBeenCalledTimes(1);
  });

  it('keeps the confirmation footer free of duplicate microphone feedback', () => {
    setup({ presented: false, canBook: false });
    const button = screen.getByRole('button', { name: 'Xác nhận đặt xe' });
    expect(button.closest('.consent-footer')?.querySelector('.call-audio-status-slot')).toBeNull();
    expect(button).toBeDisabled();
  });

  it('replaces booking with a fresh quote once the price expires', () => {
    const props = setup({ remaining: 0 });
    expect(screen.queryByRole('button', { name: 'Xác nhận đặt xe' })).toBeNull();
    expect(screen.getByRole('status')).toHaveTextContent('Báo giá đã hết hạn. Vui lòng lấy giá mới.');
    fireEvent.click(screen.getByRole('button', { name: 'Lấy báo giá mới' }));
    expect(props.onRefresh).toHaveBeenCalledTimes(1);
  });

  it('hides the background map from assistive technology', () => {
    const { container } = render(<ConsentScreen demo headingRef={createRef()} bookingFor="SELF" pickup={{ label: 'A', location: null }}
      dropoff={{ label: 'B', location: null }} summaryText="S" amount={null} fareBasis={null} remaining={10} presented canBook
      onBook={vi.fn()} canRefresh onRefresh={vi.fn()} changeLocked={false} onChangeOption={vi.fn()} canRetryPresentation onRetryPresentation={vi.fn()} />);
    expect(container.querySelector('.consent-map-bg')).toHaveAttribute('aria-hidden', 'true');
    expect(screen.getByText('Chưa có dữ liệu')).toBeInTheDocument();
  });
});
