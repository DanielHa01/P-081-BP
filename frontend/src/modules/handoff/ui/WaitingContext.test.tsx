import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CustomerHandoff } from './CustomerHandoff';
import { displayHandoffSummary, WaitingContext } from './WaitingContext';

describe('H1 waiting for a human', () => {
  it('localizes only the known default summary', () => {
    expect(displayHandoffSummary('Customer requested assistance.')).toBe('Khách đã yêu cầu gặp nhân viên hỗ trợ.');
    expect(displayHandoffSummary('Customer requested assistance. [redacted]')).toBe('Customer requested assistance. [redacted]');
  });
  it('shows only the context the server sent', () => {
    render(<WaitingContext context={{ summary_redacted: 'Khách cần đặt xe cho mẹ.', booking_for: 'OTHER', quote_id: null, missing_slots: ['DROPOFF'],
      route: { pickup: { display_address: 'Ga Hà Nội' }, dropoff: null, confirmed: false, confirmed_context_revision: null } }} />);
    const card = screen.getByRole('region', { name: 'Ngữ cảnh cuộc gọi' });
    expect(card).toHaveTextContent('Khách cần đặt xe cho mẹ.');
    expect(within(card).getByText('Ga Hà Nội')).toBeInTheDocument();
    const facts = [...card.querySelectorAll('dl > div')].map((item) => [item.querySelector('dt')?.textContent, item.querySelector('dd')?.textContent]);
    expect(facts).toEqual([['Điểm đón', 'Ga Hà Nội'], ['Điểm đến', 'Chưa có'], ['Người đi', 'Đặt hộ'], ['Báo giá', 'Chưa có báo giá']]);
    expect(within(card).getByText('Cần bổ sung điểm đến')).toBeInTheDocument();
  });

  it('falls back when the context is empty', () => {
    render(<WaitingContext context={undefined} />);
    expect(screen.getByText('Chưa có tóm tắt từ hệ thống.')).toBeInTheDocument();
    expect(screen.queryByText('Chi tiết hành trình')).not.toBeInTheDocument();
    expect(screen.queryByText(/^Cần bổ sung/)).not.toBeInTheDocument();
  });

  it('shows the journey and booking receipt without a request summary after an operator takes the case', () => {
    const route = { pickup: { display_address: 'Ga Hà Nội' }, dropoff: { display_address: 'Nhà Hát Lớn' } };
    const view = render(<WaitingContext assisted context={{ route, summary_redacted: 'Customer requested assistance.' }} fare="75.000 ₫" />);
    const card = screen.getByRole('region', { name: 'Thông tin hành trình' });
    expect(within(card).getByText('Ga Hà Nội')).toBeInTheDocument();
    expect(within(card).getByText('Nhà Hát Lớn')).toBeInTheDocument();
    expect(within(card).getByText('75.000 ₫')).toBeInTheDocument();
    expect(card).toHaveTextContent('Bác xác nhận hành trình và giá bằng lời nói.');
    expect(card).not.toHaveTextContent('Khách đã yêu cầu gặp nhân viên hỗ trợ.');

    view.rerender(<WaitingContext assisted context={{ route, booking_id: 'booking-a' }} fare="75.000 ₫" receipt="Đã xác nhận · GSM-081" />);
    expect(within(card).getByRole('status')).toHaveTextContent('GSM-081');
    expect(within(card).getByText('Ga Hà Nội')).toBeInTheDocument();
    expect(card).not.toHaveTextContent('Chưa có tóm tắt từ hệ thống.');
  });

  it('keeps withdraw before refresh while waiting and drops it afterwards', () => {
    const onWithdraw = vi.fn();
    const props = { error: '', canRetry: false, voiceConfigured: false, contextSent: false,
      onWithdraw, onRefresh: vi.fn(), onRetry: vi.fn() };
    const view = render(<CustomerHandoff status="WAITING" {...props} />);
    expect(screen.getAllByRole('button').map((item) => item.textContent?.trim())).toEqual(['Rút yêu cầu hỗ trợ', 'Cập nhật trạng thái']);
    expect(screen.getByRole('heading', { name: 'Đang chờ nhân viên hỗ trợ' })).toBeInTheDocument();
    expect(screen.getAllByText('Chưa có thông tin')).toHaveLength(2);
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument();
    expect(screen.queryByText('Ngữ cảnh đã gửi')).not.toBeInTheDocument();
    expect(screen.queryByText(/microphone|mic đang/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' }));
    expect(onWithdraw).toHaveBeenCalledOnce();
    view.rerender(<CustomerHandoff status="CANCELLED" {...props} />);
    expect(screen.queryByRole('button', { name: 'Rút yêu cầu hỗ trợ' })).not.toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Đã rút yêu cầu hỗ trợ.');
  });
});
