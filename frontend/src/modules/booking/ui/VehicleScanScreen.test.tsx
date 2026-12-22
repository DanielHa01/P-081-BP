import { createRef } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { VehicleScanScreen } from './VehicleScanScreen';
import { bookingAssignment } from '../model/public-booking';

vi.mock('@/shared/config/env', () => ({ env: { vietmapTileKey: '' } }));
const base = {
  demo: true, pickup: { label: 'Ga Hà Nội', location: null }, dropoff: { label: 'Công viên Thống Nhất', location: null },
  serviceName: 'Xanh Car', distanceM: 5000, fare: 54500,
};

describe('VehicleScanScreen (C5.5)', () => {
  it('C5.5a shows the requested trip and keeps the radar out of the accessibility tree', () => {
    const { container } = render(<VehicleScanScreen {...base} status="dispatching" actions={<button type="button">Cập nhật trạng thái</button>} />);
    expect(screen.getByRole('status')).toHaveTextContent('Đang tìm xe phù hợp');
    expect(screen.getByText('Ga Hà Nội → Công viên Thống Nhất')).toBeInTheDocument();
    expect(screen.getByText('5 km')).toBeInTheDocument();
    expect(screen.getByText('54.500 đ')).toBeInTheDocument();
    expect(screen.getByText(/Radar hiển thị tiến trình tìm xe/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cập nhật trạng thái' })).toBeInTheDocument();
    expect(container.querySelector('.radar-scan-stage')).toHaveAttribute('aria-hidden', 'true');
    expect(screen.queryByText(/Đặt xe thành công/)).toBeNull();
  });

  it('describes the in-flight request while posting', () => {
    render(<VehicleScanScreen {...base} status="posting" />);
    expect(screen.getByText('Đang gửi yêu cầu đặt xe tới hệ thống…')).toBeInTheDocument();
    expect(screen.queryByText('Điều phối mô phỏng')).toBeNull();
  });

  it('identifies a motorbike and describes reconciliation without claiming a vehicle was found', () => {
    const { container } = render(<VehicleScanScreen {...base} vehicleCategory="MOTORBIKE" status="checking" />);
    expect(screen.getByRole('status')).toHaveTextContent('Đang kiểm tra yêu cầu');
    expect(container.querySelectorAll('.radar-vehicle[data-category="MOTORBIKE"] img[src*="bike"]')).toHaveLength(4);
    expect(screen.queryByText(/Đặt xe thành công/)).toBeNull();
  });

  it('C5.5b announces the booking code from the server and only shows granted dispatch facts', () => {
    const onContinue = vi.fn();
    const { container } = render(<VehicleScanScreen {...base} status="dispatching" found={{ headingRef: createRef(), code: 'GSM-261108',
      serviceName: 'Xanh Car', assignment: bookingAssignment({ dispatch_snapshot: {
        vehicle_ref: 'fleet-0007', model_name: 'VinFast VF e34', catalog_vehicle_code: 'VN-0007',
        driver_display_name: 'Nguyễn Văn Minh', eta_s: 221,
      } }), distanceM: 5000, onContinue }} />);
    expect(screen.getByRole('heading', { name: 'Tìm thấy Xanh Car cho bác!' })).toBeInTheDocument();
    expect(container.querySelector('.found-receipt')).toHaveTextContent('Đã xác nhận chuyến · Mã chuyến của bácGSM-261108');
    expect(screen.getByText('VinFast VF e34')).toBeInTheDocument();
    expect(screen.getByText('Nguyễn Văn Minh')).toBeInTheDocument();
    expect(screen.getByText('VN-0007')).toBeInTheDocument();
    expect(screen.getByText(/Dự kiến đến đón sau/)).toHaveTextContent('Dự kiến đến đón sau 4 phút');
    expect(screen.queryByText(/Pin/)).toBeNull();
    expect(container.querySelector('.scan-sidebar')).toHaveAttribute('inert');
    fireEvent.click(screen.getByRole('button', { name: 'Xem thông tin chuyến' }));
    expect(onContinue).toHaveBeenCalledTimes(1);
  });

  it.each([undefined, -1, Infinity, NaN])('keeps an allocated vehicle visible without an ETA for %s', (eta) => {
    render(<VehicleScanScreen {...base} status="dispatching" found={{ headingRef: createRef(), code: 'GSM-1',
      serviceName: 'Xanh Car', assignment: bookingAssignment({ dispatch_snapshot: {
        vehicle_ref: 'fleet-0007', model_name: 'VinFast VF e34', eta_s: eta,
      } }), distanceM: null, onContinue: vi.fn() }} />);
    expect(screen.getByText('VinFast VF e34')).toBeInTheDocument();
    expect(screen.queryByText(/Dự kiến đến đón/)).toBeNull();
  });

  it('C5.5b falls back to a confirmation heading without dispatch data', () => {
    render(<VehicleScanScreen {...base} status="dispatching" found={{ headingRef: createRef(), code: 'GSM-1',
      serviceName: null, assignment: null, distanceM: null, onContinue: vi.fn() }} />);
    expect(screen.getByRole('heading', { name: 'Chuyến đi của bác đã được xác nhận' })).toBeInTheDocument();
    expect(screen.getByText('ĐÃ XÁC NHẬN CHUYẾN')).toBeInTheDocument();
    expect(screen.queryByText('Đã tìm thấy xe cho bác.')).toBeNull();
  });
});
