import { render, screen, within } from '@testing-library/react';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { PrivacyPage } from './PrivacyPage';

function renderPage() {
  const router = createMemoryRouter([{ path: '/privacy', element: <PrivacyPage /> }], { initialEntries: ['/privacy'] });
  render(<RouterProvider router={router} />);
}

describe('PrivacyPage', () => {
  it('states the mechanisms that run today, without login', () => {
    renderPage();
    expect(screen.getByRole('heading', { level: 1, name: 'Dữ liệu của bạn được dùng thế nào' })).toBeInTheDocument();
    expect(screen.getByText(/Không lưu giọng nói/)).toBeInTheDocument();
    expect(screen.getByText(/Che thông tin định danh trước khi gửi AI/)).toBeInTheDocument();
    expect(screen.getByText(/AI không tự đặt xe/)).toBeInTheDocument();
  });

  it('lists every external processor with its region', () => {
    renderPage();
    const table = screen.getAllByRole('table')[1];
    for (const [service, region] of [['DeepSeek', 'Trung Quốc'], ['VietMap', 'Việt Nam'], ['Speech-to-Text', 'asia-southeast1']]) {
      const row = within(table).getByRole('row', { name: new RegExp(service) });
      expect(row).toHaveTextContent(region);
    }
  });

  it('is honest about what is not masked or not yet deletable', () => {
    renderPage();
    expect(screen.getByText(/Địa chỉ đón và đến là thông tin cần để đặt xe nên không được che/)).toBeInTheDocument();
    expect(screen.getByText(/Chưa có nút tự xóa tài khoản/)).toBeInTheDocument();
  });
});
