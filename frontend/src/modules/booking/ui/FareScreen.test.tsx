import { createRef } from 'react';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { FareScreen } from './FareScreen';
import type { ServiceOption } from '../model/service-option';

const route = { provider: 'GOOGLE', travel_mode: 'DRIVE', distance_m: 5000, duration_s: 720 };
const car: ServiceOption = { option_id: 'car', service_name: 'Xanh Car', fare_vnd: 54500, fare_basis: 'PROJECT_DEMO', eta_s: 240, vehicle_ready: true, vehicle_category: 'CAR', route };
const premium: ServiceOption = { ...car, option_id: 'premium', service_name: 'Xanh Premium', fare_vnd: 68000, eta_s: 300 };
const bike: ServiceOption = { ...car, option_id: 'bike', service_name: 'Xanh Bike', fare_vnd: 30000, vehicle_category: 'MOTORBIKE' };

function setup(overrides: Partial<Parameters<typeof FareScreen>[0]> = {}) {
  const props = {
    headingRef: createRef<HTMLHeadingElement>(), options: [car, premium, bike], selectedId: '', onSelect: vi.fn(),
    category: null, onCategory: vi.fn(), isDisabled: () => false, remaining: 270, pickup: 'Ga Hà Nội', dropoff: 'Công viên Thống Nhất',
    availability: [], canContinue: false, onContinue: vi.fn(), canRefresh: true, onRefresh: vi.fn(),
    onFareOnly: vi.fn(), onEditTrip: vi.fn(), locked: false, replay: <button type="button" aria-label="Nghe lại báo giá" />, ...overrides,
  };
  render(<FareScreen {...props} />);
  return props;
}

describe('FareScreen (C4)', () => {
  it('shows only the active category with server prices, ETA and route', () => {
    setup();
    const group = screen.getByRole('group', { name: 'Chọn phương án' });
    expect(within(group).getAllByRole('radio')).toHaveLength(2);
    expect(within(group).getByRole('radio', { name: /Xanh Car/ })).toBeInTheDocument();
    expect(within(group).queryByRole('radio', { name: /Xanh Bike/ })).toBeNull();
    expect(screen.getByText('54.500 đ')).toBeInTheDocument();
    expect(screen.getAllByText('Đón trong ~4 phút').length).toBeGreaterThan(0);
    expect(screen.getAllByText('12 phút di chuyển · 5 km')).toHaveLength(2);
    expect(screen.getByText('Giá thấp nhất').closest('label')).toHaveTextContent('Xanh Car');
  });

  it('switches vehicle category through the folder tabs', () => {
    const props = setup();
    expect(screen.getByRole('button', { name: 'Ô tô' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: 'Xe máy' }));
    expect(props.onCategory).toHaveBeenCalledWith('MOTORBIKE');
  });

  it('hides tabs when the quote has a single category', () => {
    setup({ options: [car] });
    expect(screen.queryByRole('group', { name: 'Loại phương tiện' })).toBeNull();
  });

  it('selects an option and continues with its name', () => {
    const props = setup({ selectedId: 'premium', canContinue: true });
    fireEvent.click(screen.getByRole('radio', { name: /Xanh Car/ }));
    expect(props.onSelect).toHaveBeenCalledWith('car');
    expect(screen.getByText('Cước dự kiến cho Xanh Premium là 68.000 đ.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Tiếp tục với Xanh Premium/ }));
    expect(props.onContinue).toHaveBeenCalledTimes(1);
  });

  it('keeps the active countdown out of live regions', () => {
    setup();
    const timer = screen.getByText('04:30');
    expect(timer.closest('[aria-live], [role="status"], [role="alert"]')).toBeNull();
  });

  it('announces expiry once and offers a fresh quote', () => {
    const props = setup({ remaining: 0, canContinue: true, selectedId: car.option_id });
    expect(screen.getByRole('status')).toHaveTextContent('Báo giá đã hết hạn');
    expect(screen.getByRole('button', { name: /Tiếp tục/ })).toBeDisabled();
    expect(screen.getByRole('radio', { name: /Xanh Car/ })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Lấy báo giá mới' }));
    expect(props.onRefresh).toHaveBeenCalledTimes(1);
  });

  it.each([
    { options: [car], expected: null },
    { options: [car, { ...premium, fare_vnd: car.fare_vnd }], expected: null },
    { options: [{ ...car, vehicle_ready: false }, premium, { ...premium, option_id: 'plus', fare_vnd: 105000 }], expected: 'Xanh Premium' },
    { options: [car, { ...premium, fare_vnd: -1 }], expected: null },
  ])('labels the lowest price only when eligible prices differ ($expected)', ({ options, expected }) => {
    setup({ options });
    const badge = screen.queryByText('Giá thấp nhất');
    if (expected) expect(badge?.closest('label')).toHaveTextContent(expected);
    else expect(badge).toBeNull();
  });

  it('excludes options locked by the caller from the price comparison', () => {
    setup({ isDisabled: (option) => option.option_id === car.option_id });
    expect(screen.queryByText('Giá thấp nhất')).toBeNull();
  });

  it('renders ETA, route duration and distance independently when a field is missing', () => {
    setup({ options: [
      { ...car, eta_s: Number.NaN, route: { ...route, distance_m: Number.NaN } },
      { ...premium, route: { ...route, duration_s: Number.NaN, distance_m: 750 } },
    ] });
    const first = screen.getByRole('radio', { name: /Xanh Car/ }).closest('label');
    const second = screen.getByRole('radio', { name: /Xanh Premium/ }).closest('label');
    expect(first).toHaveTextContent('Chưa có thời gian đón');
    expect(first).toHaveTextContent('12 phút di chuyển');
    expect(first).not.toHaveTextContent('km');
    expect(second).toHaveTextContent('Đón trong ~5 phút');
    expect(second).toHaveTextContent('0,75 km');
    expect(second).not.toHaveTextContent('di chuyển');
  });

  it('uses one fare label and reports unavailable categories', () => {
    setup({ options: [bike], availability: [{ category: 'CAR', text: 'Ô tô điện: chưa có xe phù hợp.' }] });
    expect(screen.getByText('Giá trọn gói')).toBeInTheDocument();
    expect(screen.queryByText(/Giá mẫu/)).not.toBeInTheDocument();
    expect(screen.getByText('Ô tô điện: chưa có xe phù hợp.')).toBeInTheDocument();
  });
});
