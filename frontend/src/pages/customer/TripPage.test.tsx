import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/shared/api';
import { ThemeProvider } from '@/shared/theme/ThemeProvider';
import { TripPage } from './TripPage';

const confirmed = {
  kind: 'BOOKING', booking_id: 'b1', booking_code: 'GSM-DEMO-261108', status: 'CONFIRMED', fare_vnd: 54500, fare_basis: 'PROJECT_DEMO',
  pickup: { display_address: 'Ga Hà Nội' }, dropoff: { display_address: 'Công viên Thống Nhất' }, service_name: 'Xanh Car',
  booking_for: 'OTHER', dispatch_mode: 'SIMULATED', dispatch_snapshot: {
    vehicle_ref: 'fleet-01', vehicle_label: 'VinFast Evo Grand · VN-SIM-0001', model_name: 'VinFast Evo Grand',
    catalog_vehicle_code: 'VN-SIM-0001', vehicle_source: 'SIMULATED_CATALOG', plate_display: null, driver_display_name: 'Nguyễn Văn Minh',
  },
  route: { distance_m: 5000, duration_s: 720 }, created_at: '2026-11-20T02:46:00Z',
};
const legacy = { kind: 'BOOKING', booking_id: 'b2', booking_code: 'GSM-LEGACY', status: 'NO_VEHICLE',
  pickup: { display_address: 'A' }, dropoff: { display_address: 'B' } };
const gateway = {
  listBookings: vi.fn(async (): Promise<{ items: Record<string, unknown>[]; next_cursor: string | null; has_more: boolean }> => ({ items: [confirmed, legacy], next_cursor: null, has_more: false })),
  createCall: vi.fn(async () => ({ call_session_id: 'new-call', context_revision: 1 })),
  getOperation: vi.fn(),
  rebook: vi.fn(async () => ({ call_session_id: 'new-call', context_revision: 2 })),
  getBooking: vi.fn(async (id: string) => (id === 'b1' ? confirmed : legacy)),
};
vi.mock('@/modules/booking', async (original) => ({ ...await original<object>(), useRideGateway: () => gateway }));
vi.mock('@/shared/config', () => ({ env: { demo: false } }));

function renderPage(entry = '/customer/trips') {
  const router = createMemoryRouter([{ path: '/customer/trips', element: <TripPage /> }, { path: '*', element: <p>Khác</p> }],
    { initialEntries: ['/before', entry] });
  return { router, ...render(<ThemeProvider><RouterProvider router={router} /></ThemeProvider>) };
}

describe('TripPage (C8/C9)', () => {
  it('lists trips as selectable cards with status, route, service and fare', async () => {
    renderPage();
    const list = screen.getByRole('region', { name: 'Danh sách booking' });
    await within(list).findByText('GSM-261108');
    expect(within(list).getByText('2 chuyến')).toBeInTheDocument();
    const statuses = [...list.querySelectorAll('.trip-status')].map((item) => [item.textContent?.trim(), item.classList.contains('booked') ? 'booked' : 'failed']);
    expect(statuses).toEqual([['Trạng thái: Đã xác nhận', 'booked'], ['Trạng thái: Không có xe', 'failed']]);
    expect(within(list).getByText('54.500 đ')).toBeInTheDocument();
    expect(within(list).getByText(/Xanh Car/)).toHaveTextContent('Xanh Car');
    expect(within(list).getByRole('button', { name: 'Xem chi tiết GSM-261108' })).toHaveAttribute('aria-pressed', 'false');
    expect(await screen.findByRole('heading', { name: 'GSM-261108' })).toBeInTheDocument();
  });

  it('shows only persisted facts in the detail and keeps copy before rebook', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Xem chi tiết GSM-261108' }));
    const detail = screen.getByRole('article', { name: 'Chi tiết booking' });
    await within(detail).findByRole('heading', { name: 'GSM-261108' });
    expect(within(detail).getByText('5 km · 12 phút')).toBeInTheDocument();
    expect(within(detail).getByText('Ga Hà Nội')).toBeInTheDocument();
    const vehicleDetails = within(detail.querySelector('details')!);
    expect(vehicleDetails.getByText('VinFast Evo Grand')).toBeInTheDocument();
    expect(vehicleDetails.getByText('Nguyễn Văn Minh')).toBeInTheDocument();
    expect(vehicleDetails.getByText('VN-0001')).toBeInTheDocument();
    expect(vehicleDetails.getByText('Mã xe')).toBeInTheDocument();
    expect(vehicleDetails.queryByText('Biển số')).toBeNull();
    expect(within(detail).queryByText(/GSM-DEMO|VN-SIM/)).toBeNull();
    expect(within(detail).getByText('Đặt hộ người khác')).toBeInTheDocument();
    expect(within(detail).queryByText('Điều phối mô phỏng')).toBeNull();
    const buttons = within(detail).getAllByRole('button').map((item) => item.textContent?.trim());
    expect(buttons).toEqual(['Sao chép mã', 'Xem biên lai', 'Đặt lại hành trình', 'Về danh sách']);
    expect(screen.getByRole('button', { name: 'Xem chi tiết GSM-261108' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('opens the assigned vehicle map for the selected booking and links back to its details', async () => {
    const { router } = renderPage('/customer/trips?bookingId=b1');
    const link = await screen.findByRole('link', { name: 'Xem vị trí tài xế' });
    fireEvent.click(link);
    const map = await screen.findByRole('region', { name: 'Vị trí xe và đường tới điểm đón' });
    expect(map).toHaveAttribute('data-frame', 'C6');
    expect(within(map).getByText('GSM-261108')).toBeInTheDocument();
    expect(within(map).getByText(/Nguyễn Văn Minh/)).toBeInTheDocument();
    fireEvent.click(within(map).getByRole('link', { name: 'Xem chi tiết chuyến' }));
    await screen.findByRole('heading', { name: 'GSM-261108' });
    expect(router.state.location.search).toBe('?bookingId=b1');
    expect(gateway.createCall).not.toHaveBeenCalled();
    expect(gateway.rebook).not.toHaveBeenCalled();
  });

  it('opens the details for a trip without an assignment even on a direct driver map link', async () => {
    renderPage('/customer/trips?bookingId=b2&view=driver');
    await screen.findByRole('heading', { name: 'GSM-LEGACY' });
    expect(screen.queryByRole('link', { name: 'Xem vị trí tài xế' })).toBeNull();
    expect(screen.queryByRole('region', { name: 'Vị trí xe và đường tới điểm đón' })).toBeNull();
  });

  it('falls back to "Chưa có thông tin" for legacy bookings without route or rider', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Xem chi tiết GSM-LEGACY' }));
    const detail = screen.getByRole('article', { name: 'Chi tiết booking' });
    await within(detail).findByRole('heading', { name: 'GSM-LEGACY' });
    expect(within(detail).getByText('Chưa có bản đồ cho chuyến này.')).toBeInTheDocument();
    expect(within(detail).getAllByText('Chưa có thông tin')).toHaveLength(3);
    fireEvent.click(within(detail).getByRole('button', { name: 'Về danh sách' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Xem chi tiết GSM-LEGACY' })).toHaveFocus());
    expect(await screen.findByRole('heading', { name: 'GSM-261108' })).toBeInTheDocument();
  });

  it('commits only the current selection when requests finish out of order and restores selection on Back', async () => {
    let finishFirst!: (value: typeof confirmed) => void;
    gateway.getBooking.mockImplementationOnce(() => new Promise(resolve => { finishFirst = resolve; }));
    const { router } = renderPage();
    const first = await screen.findByRole('button', { name: 'Xem chi tiết GSM-261108' });
    const second = screen.getByRole('button', { name: 'Xem chi tiết GSM-LEGACY' });
    fireEvent.click(first);
    await waitFor(() => expect(gateway.getBooking).toHaveBeenCalledWith('b1'));
    fireEvent.click(second);
    const current = await screen.findByRole('heading', { name: 'GSM-LEGACY' });
    await act(async () => { finishFirst(confirmed); });
    expect(router.state.location.search).toBe('?bookingId=b2');
    expect(current).toHaveFocus();
    expect(second).toHaveAttribute('aria-pressed', 'true');
    expect(screen.queryByRole('heading', { name: 'GSM-261108' })).toBeNull();
    await act(async () => { await router.navigate(-1); });
    await waitFor(() => expect(screen.getByRole('heading', { name: 'GSM-261108' })).toHaveFocus());
    await act(async () => { await router.navigate(-1); });
    expect(first).toHaveFocus();
    expect(first).toHaveAttribute('aria-pressed', 'false');
  });

  it('loads a direct URL, lets a transient detail failure retry and never exposes an inaccessible booking', async () => {
    gateway.getBooking.mockRejectedValueOnce(new Error('offline'));
    renderPage('/customer/trips?bookingId=b1');
    expect(await screen.findByRole('alert')).toHaveTextContent('Chưa tải được chi tiết chuyến');
    fireEvent.click(screen.getByRole('button', { name: 'Thử lại chi tiết' }));
    await waitFor(() => expect(screen.getByRole('heading', { name: 'GSM-261108' })).toHaveFocus());
    gateway.getBooking.mockRejectedValueOnce(new ApiError('Forbidden', 403, 'FORBIDDEN'));
    fireEvent.click(screen.getByRole('button', { name: 'Xem chi tiết GSM-LEGACY' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('không có quyền xem');
    expect(screen.queryByRole('heading', { name: 'GSM-261108' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Đặt lại hành trình' })).toBeNull();
  });

  it('retries a failed list then appends cursor results without duplicate rows', async () => {
    gateway.listBookings.mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce({ items: [confirmed], has_more: true, next_cursor: 'page-2' })
      .mockResolvedValueOnce({ items: [confirmed, legacy], has_more: false, next_cursor: null });
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Không thể tải danh sách chuyến');
    fireEvent.click(screen.getByRole('button', { name: 'Thử tải lại' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Tải thêm' }));
    await screen.findByRole('button', { name: 'Xem chi tiết GSM-LEGACY' });
    expect(screen.getAllByRole('button', { name: 'Xem chi tiết GSM-261108' })).toHaveLength(1);
    gateway.listBookings.mockResolvedValueOnce({ items: [], next_cursor: null, has_more: false });
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'GSM-DEMO-NONE' } });
    fireEvent.click(screen.getByRole('button', { name: 'Tìm chuyến' }));
    expect(screen.getByRole('status')).toHaveTextContent('Đang tải');
    expect(await screen.findByText('Không tìm thấy chuyến khớp bộ lọc.')).toBeInTheDocument();
  });


  it('pages loaded trips in groups of two and previews the first trip on the selected page', async () => {
    const extra = [
      { ...confirmed, booking_id: 'b3', booking_code: 'GSM-THIRD' },
      { ...legacy, booking_id: 'b4', booking_code: 'GSM-FOURTH' },
    ];
    gateway.listBookings.mockResolvedValueOnce({ items: [confirmed, legacy], has_more: true, next_cursor: 'next' })
      .mockResolvedValueOnce({ items: [extra[1]], has_more: false, next_cursor: null });
    gateway.getBooking.mockImplementationOnce(async () => confirmed).mockImplementationOnce(async () => extra[1]);
    renderPage();
    await screen.findByRole('heading', { name: 'GSM-261108' });
    expect(screen.queryByRole('button', { name: 'Trang 2' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Tải thêm' }));
    const next = await screen.findByRole('button', { name: 'Trang sau' });
    expect(screen.getAllByRole('button', { name: /^Xem chi tiết GSM-/ })).toHaveLength(2);
    fireEvent.click(next);
    expect(await screen.findByRole('heading', { name: 'GSM-FOURTH' })).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: /^Xem chi tiết GSM-/ })).toHaveLength(1);
    expect(screen.getByRole('button', { name: 'Trang 2' })).toHaveAttribute('aria-current', 'page');
  });

  it('keeps rebook on the selected trip during a delayed create and prevents duplicate writes', async () => {
    let release!: (value: { call_session_id: string; context_revision: number }) => void;
    gateway.createCall.mockImplementationOnce(() => new Promise(resolve => { release = resolve; }));
    const { router } = renderPage('/customer/trips?bookingId=b1');
    await screen.findByRole('heading', { name: 'GSM-261108' });
    const rebook = screen.getByRole('button', { name: 'Đặt lại hành trình' });
    fireEvent.click(rebook);
    fireEvent.click(rebook);
    const back = screen.getByRole('button', { name: 'Về danh sách' });
    expect(back).toBeDisabled();
    fireEvent.click(back);
    await act(async () => { await router.navigate(-1); });
    expect(router.state.location.search).toBe('?bookingId=b1');
    expect(screen.getByText('Hãy kiểm tra yêu cầu trước khi chuyển trang.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Ở lại trang' }));
    await act(async () => { release({ call_session_id: 'new-call', context_revision: 1 }); });
    expect(router.state.location.pathname).toBe('/customer/call');
    expect(gateway.createCall).toHaveBeenCalledTimes(1);
    expect(gateway.rebook).toHaveBeenCalledTimes(1);
  });


  it('reconciles an uncertain rebook and retries the identical command only after a missing operation', async () => {
    gateway.rebook.mockRejectedValueOnce(new Error('reply lost'));
    gateway.getOperation.mockRejectedValueOnce(new ApiError('Missing operation', 404));
    const { router } = renderPage('/customer/trips?bookingId=b1');
    await screen.findByRole('heading', { name: 'GSM-261108' });
    fireEvent.click(screen.getByRole('button', { name: 'Đặt lại hành trình' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Kiểm tra yêu cầu đặt lại' }));
    const original = gateway.rebook.mock.calls.at(-1);
    expect(gateway.getOperation).toHaveBeenCalledWith(expect.any(String), 'REBOOK');
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi lại cùng mã yêu cầu' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/customer/call'));
    expect(gateway.rebook.mock.calls.at(-1)).toEqual(original);
  });

});
