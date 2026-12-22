import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BookingSnapshot } from './BookingSnapshot';

describe('booking snapshot', () => {
  it.each(['PENDING_DISPATCH', 'CONFIRMED', 'FAILED'])('renders server snapshot for %s', (status) => {
    render(<BookingSnapshot booking={{ kind: 'BOOKING', status, pickup: { display_address: 'Điểm đón chuẩn' },
      dropoff: { display_address: 'Điểm đến chuẩn' }, service_name: 'Eco', fare_vnd: 38350, dispatch_mode: 'SIMULATED' }} />);
    expect(screen.getByText('Điểm đón: Điểm đón chuẩn')).toBeInTheDocument();
    expect(screen.getByText('Điểm đến: Điểm đến chuẩn')).toBeInTheDocument();
    expect(screen.getByText('Phương án: Eco')).toBeInTheDocument();
    expect(screen.getByText(/38.350 đ/)).toBeInTheDocument();
    expect(screen.queryByText('Điều phối mô phỏng')).toBeNull();
    if (status === 'CONFIRMED') expect(screen.getByText('Đang chờ thông tin xe')).toBeInTheDocument();
  });
  it.each([['PUBLIC_REFERENCE_ESTIMATE', 'Giá tham khảo'], [undefined, 'Chưa có thông tin nguồn giá']])('labels basis %s independently of dispatch', (basis, label) => {
    render(<BookingSnapshot booking={{ kind: 'BOOKING', fare_basis: basis, dispatch_mode: 'SIMULATED' }} />);
    expect(screen.getByText(label)).toBeInTheDocument();
    expect(screen.queryByText('Điều phối mô phỏng')).toBeNull();
  });
  it('does not invent a booking snapshot for an operation', () => {
    const { container } = render(<BookingSnapshot booking={{ kind: 'OPERATION', status: 'PROCESSING' }} />);
    expect(container).toBeEmptyDOMElement();
  });
});
