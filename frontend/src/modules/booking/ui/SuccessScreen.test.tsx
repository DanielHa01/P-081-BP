import { createRef } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { SuccessScreen } from './SuccessScreen';

function setup(overrides: Partial<Parameters<typeof SuccessScreen>[0]> = {}) {
  const props = {
    headingRef: createRef<HTMLHeadingElement>(), code: 'GSM-261108', copied: false, onCopy: vi.fn(),
    pickup: 'Ga Hà Nội', dropoff: 'Công viên Thống Nhất', distanceM: 5000, bookingFor: 'SELF',
    serviceName: 'Xanh Car', assignment: { vehicle: 'VinFast VF e34', plate: '', fleetNumber: 'VN-0007', driver: 'Nguyễn Văn Minh', driverRef: '' },
    fare: 54500, fareBasis: 'PROJECT_DEMO',
    detailLink: <a href="/customer/trips">Xem chi tiết chuyến</a>, map: <div data-testid="map" />, ...overrides,
  };
  const view = render(<SuccessScreen {...props} />);
  return { props, ...view };
}

describe('SuccessScreen (C6)', () => {
  it('announces success and shows the persisted booking snapshot', () => {
    setup();
    expect(screen.getAllByRole('status')[0]).toHaveTextContent('Đặt xe thành công');
    expect(screen.getByRole('heading', { name: 'Chuyến đi của bác đã được xác nhận' })).toBeInTheDocument();
    expect(screen.getByText('GSM-261108')).toBeInTheDocument();
    expect(screen.getByText('Ga Hà Nội → Công viên Thống Nhất')).toBeInTheDocument();
    expect(screen.getByText('Dòng xe: VinFast VF e34')).toBeInTheDocument();
    expect(screen.getByText('Tài xế: Nguyễn Văn Minh')).toBeInTheDocument();
    expect(screen.getByText('Mã xe: VN-0007')).toBeInTheDocument();
    expect(screen.getByText('Đã tìm thấy xe')).toBeInTheDocument();
    expect(screen.queryByText('~4 phút')).toBeNull();
    expect(screen.getByText('54.500 đ')).toBeInTheDocument();
    expect(screen.queryByText('Giá mô phỏng')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Xem chi tiết chuyến' })).toBeInTheDocument();
    expect(screen.getByTestId('map')).toBeInTheDocument();
  });

  it('copies the code and confirms it politely', () => {
    const { props, rerender } = setup();
    fireEvent.click(screen.getByRole('button', { name: 'Sao chép mã' }));
    expect(props.onCopy).toHaveBeenCalledTimes(1);
    rerender(<SuccessScreen {...props} copied />);
    expect(screen.getByRole('button', { name: 'Đã sao chép' })).toBeInTheDocument();
    expect(screen.getByText('Đã sao chép mã chuyến GSM-261108')).toBeInTheDocument();
  });

  it('lets the customer select a long code and read a long address when clipboard access fails', async () => {
    const code = 'GSM-' + '1234567890'.repeat(5);
    const pickup = 'Ngõ thử nghiệm, Hà Nội, '.repeat(8).trim();
    setup({ code, pickup, onCopy: vi.fn().mockResolvedValue(false) });
    expect(screen.getByText(code)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Sao chép mã' }));
    await waitFor(() => expect(screen.getByText(code)).toHaveFocus());
    expect(window.getSelection()?.toString()).toBe(code);
    expect(screen.getByText(pickup + ' → Công viên Thống Nhất')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Đã sao chép' })).toBeNull();
  });

  it('describes allocation without inferring that a vehicle is moving', () => {
    const { props, rerender } = setup({ assignment: null });
    expect(screen.getByText('Đang chờ thông tin xe')).toBeInTheDocument();
    rerender(<SuccessScreen {...props} assignment={{ vehicle: 'VinFast VF e34', plate: '', fleetNumber: '', driver: '', driverRef: '' }} />);
    expect(screen.getByText('Đã tìm thấy xe')).toBeInTheDocument();
    expect(screen.queryByText(/Xe đang tới/)).toBeNull();
  });

  it('never invents dispatch facts the server did not grant', () => {
    setup({ assignment: null, fare: null, fareBasis: null, bookingFor: 'OTHER' });
    expect(screen.getByText('Đang chờ thông tin xe')).toBeInTheDocument();
    expect(screen.queryByText(/Tài xế:/)).toBeNull();
    expect(screen.queryByText(/phút/)).toBeNull();
    expect(screen.getByText('Chưa có thông tin')).toBeInTheDocument();
    expect(screen.getByText('Đặt hộ người khác')).toBeInTheDocument();
    expect(screen.queryByText(/Pin/)).toBeNull();
  });
});
