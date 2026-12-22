import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/shared/api';
import { QueuePage } from './QueuePage';
import { waitLabel } from './queue-time';

const created = new Date(Date.now() - 134_000).toISOString();
const getOperation = vi.fn();
const gateway = {
  claim: vi.fn(),
  get: vi.fn(),
  list: vi.fn(async (): Promise<{ items: Record<string, unknown>[]; next_cursor: string | null }> => ({ items: [
    { handoff_request_id: '1f2e3d4c-aaaa', status: 'WAITING', reason_code: 'ADDRESS_UNRESOLVED', created_at: created,
      context: { summary_redacted: 'Khách ở Ga Hà Nội', route: { pickup: { display_address: 'Ga Hà Nội' } } } },
  ], next_cursor: null })),
};
vi.mock('@/modules/auth', () => ({ useAuth: () => ({ session: { user: { id: 'operator-qa' } } }) }));
vi.mock('@/modules/handoff', async (original) => ({ ...await original<object>(), useSupportGateway: () => gateway }));
vi.mock('@/modules/booking', async (original) => ({ ...await original<object>(), useRideGateway: () => ({ getOperation }) }));

describe('O1 operator queue', () => {
  it('formats the waiting time from created_at', () => {
    const now = Date.parse('2026-11-20T10:00:00Z');
    expect(waitLabel('2026-11-20T09:57:46Z', now)).toBe('02:14');
    expect(waitLabel('2026-11-20T08:30:00Z', now)).toBe('1h 30p');
    expect(waitLabel('not a date', now)).toBe('');
    expect(waitLabel(undefined, now)).toBe('');
  });

  it('shows queue metadata only, with real wait times and the claim action', async () => {
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    const table = await screen.findByRole('table');
    const row = within(table).getAllByRole('row')[1];
    expect(row).toHaveTextContent('#1f2e3d4c');
    expect(row).toHaveTextContent('Chưa rõ địa chỉ');
    expect(row).toHaveTextContent('Xem sau khi nhận');
    expect(row).toHaveTextContent(/02:1[45]/);
    expect(table).not.toHaveTextContent('Ga Hà Nội');
    expect(within(row).getByRole('button', { name: 'Nhận hỗ trợ' })).toBeEnabled();
    expect(screen.getByText('Chờ lâu nhất').nextElementSibling).toHaveTextContent(/02:1[45]/);
    expect(screen.getByLabelText('Tìm trong hàng chờ')).toBeInTheDocument();
  });
  it('retries a failed queue without fabricating tickets and renders multiple pending rows', async () => {
    gateway.list.mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce({ items: [
        { handoff_request_id: 'one', status: 'WAITING', created_at: created },
        { handoff_request_id: 'two', status: 'WAITING', created_at: created },
        { handoff_request_id: 'closed', status: 'CLAIMED', created_at: created },
      ], next_cursor: null });
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Không thể tải hàng chờ');
    expect(screen.queryByRole('button', { name: 'Nhận hỗ trợ' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Tải lại hàng chờ' }));
    expect(await screen.findAllByRole('button', { name: 'Nhận hỗ trợ' })).toHaveLength(2);
    expect(screen.queryByText('#closed')).toBeNull();
  });

  it('keeps existing rows in place and reveals new arrivals only on refresh', async () => {
    const existing = { handoff_request_id: 'existing', status: 'WAITING', created_at: created };
    const removed = { handoff_request_id: 'gone', status: 'WAITING', created_at: created };
    const arriving = { handoff_request_id: 'arriving', status: 'WAITING', created_at: created };
    const initial = { items: [existing, removed], next_cursor: null };
    const firstPage = { items: [arriving, existing], next_cursor: 'next' };
    const completed = { items: [arriving, existing], next_cursor: null };
    gateway.list.mockResolvedValueOnce(initial).mockResolvedValueOnce(firstPage).mockResolvedValueOnce(completed);
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    const retained = await screen.findByText('#existing');
    const last = within(screen.getByText('#gone').closest('tr')!).getByRole('button', { name: 'Nhận hỗ trợ' });
    last.focus();
    fireEvent(window, new Event('online'));
    const refresh = await screen.findByRole('button', { name: 'Có ca mới' });
    expect(screen.queryByText('#arriving')).not.toBeInTheDocument();
    expect(last).toHaveFocus();
    expect(screen.getByText('#existing')).toBe(retained);
    fireEvent.click(refresh);
    expect(await screen.findByText('#arriving')).toBeVisible();
    expect(screen.queryByText('#gone')).not.toBeInTheDocument();
  });

  it('searches the server and drops a late result after changing or clearing the filter', async () => {
    const matches = { items: [
      { handoff_request_id: '1f2e3d4c-aaaa', status: 'WAITING', reason_code: 'CUSTOMER_REQUEST', created_at: created },
    ], next_cursor: null };
    let settle!: (result: typeof matches) => void;
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    const search = await screen.findByLabelText('Tìm trong hàng chờ');
    await screen.findByText('Chưa rõ địa chỉ');
    gateway.list.mockImplementationOnce(() => new Promise(resolve => { settle = resolve; }));
    fireEvent.change(search, { target: { value: 'gặp nhân viên' } });
    await waitFor(() => expect(gateway.list).toHaveBeenLastCalledWith(undefined, 'gặp nhân viên'));
    gateway.list.mockResolvedValueOnce(matches);
    fireEvent.change(search, { target: { value: '#1f2e3d4c' } });
    expect(await screen.findByText('Khách yêu cầu gặp nhân viên')).toBeVisible();
    expect(gateway.list).toHaveBeenLastCalledWith(undefined, '#1f2e3d4c');
    fireEvent.change(search, { target: { value: '' } });
    expect(await screen.findByText('Chưa rõ địa chỉ')).toBeVisible();
    await act(async () => settle(matches));
    expect(screen.queryByText('Khách yêu cầu gặp nhân viên')).not.toBeInTheDocument();
  });

  it('does not append an old page after a filter takes effect', async () => {
    const old = { handoff_request_id: 'old-queue-row', status: 'WAITING', created_at: created };
    const filtered = { handoff_request_id: 'new-search-row', status: 'WAITING', created_at: created };
    let settle!: (result: { items: typeof old[]; next_cursor: null }) => void;
    gateway.list.mockResolvedValueOnce({ items: [old], next_cursor: 'old-cursor' })
      .mockImplementationOnce(() => new Promise(resolve => { settle = resolve; }))
      .mockResolvedValueOnce({ items: [filtered], next_cursor: null });
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Tải thêm' }));
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'new-search-row' } });
    await screen.findByText('#new-sear');
    await act(async () => settle({ items: [old], next_cursor: null }));
    expect(screen.queryByText('#old-queu')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Tải thêm' })).not.toBeInTheDocument();
  });


  it('offers retry only for a missing operation and clears it when the operation exists', async () => {
    gateway.claim.mockRejectedValueOnce(new Error('reply lost'));
    getOperation.mockRejectedValueOnce(new ApiError('Not found', 404))
      .mockResolvedValueOnce({ status: 'PROCESSING' })
      .mockResolvedValueOnce({ status: 'SUCCEEDED' });
    gateway.get.mockRejectedValueOnce(new ApiError('Ticket inaccessible', 404));
    const router = createMemoryRouter([{ path: '/operator/queue', element: <QueuePage /> }], { initialEntries: ['/operator/queue'] });
    render(<RouterProvider router={router} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Nhận hỗ trợ' }));
    const check = await screen.findByRole('button', { name: 'Kiểm tra yêu cầu nhận' });
    fireEvent.click(check);
    await screen.findByRole('button', { name: 'Gửi lại yêu cầu nhận' });
    fireEvent.click(check);
    expect(await screen.findByText('Yêu cầu nhận hỗ trợ đang xử lý.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Gửi lại yêu cầu nhận' })).toBeNull();
    fireEvent.click(check);
    expect(await screen.findByText(/không còn quyền xem ca này/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Gửi lại yêu cầu nhận' })).toBeNull();
    expect(gateway.claim).toHaveBeenCalledTimes(1);
    expect(router.state.location.pathname).toBe('/operator/queue');
  });

});
