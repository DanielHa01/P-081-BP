import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { PhoneOtpForm } from './PhoneOtpForm';

const requestPhoneOtp = vi.fn(async () => ({ id: 'challenge-1', expiresAt: Date.now() + 300_000, resendAfterSeconds: 60 }));
let status = 'idle';
vi.mock('../model/useAuth', () => ({ useAuth: () => ({ requestPhoneOtp, verifyPhoneOtp: vi.fn(), status }) }));
vi.mock('./firebase-verifier', () => ({ createPhoneVerifier: async () => undefined }));

describe('A1/A2 phone OTP form', () => {
  it('waits for session restoration before letting the user enter a destination', () => {
    status = 'loading';
    const form = <PhoneOtpForm phoneMode="EMULATOR" onAuthenticated={vi.fn()} />;
    try {
      const { rerender } = render(form);
      expect(screen.getByLabelText('Địa chỉ email')).toHaveAttribute('readonly');
      expect(screen.getByRole('radio', { name: 'SMS' })).toBeDisabled();
      status = 'idle';
      rerender(<PhoneOtpForm phoneMode="EMULATOR" onAuthenticated={vi.fn()} />);
      expect(screen.getByLabelText('Địa chỉ email')).not.toHaveAttribute('readonly');
      expect(screen.getByRole('radio', { name: 'SMS' })).toBeEnabled();
    } finally {
      status = 'idle';
    }
  });

  it('masks the number on A2 and keeps change-number, resend and verify in export order', async () => {
    const { container } = render(<PhoneOtpForm phoneMode="EMULATOR" onAuthenticated={vi.fn()} />);
    expect(container.querySelector('form')).toHaveAttribute('data-frame', 'A1');
    fireEvent.click(screen.getByRole('radio', { name: 'SMS' }));
    fireEvent.change(screen.getByLabelText('Số điện thoại'), { target: { value: '090 123 4567' } });
    fireEvent.click(screen.getByRole('button', { name: 'Nhận mã OTP' }));
    await waitFor(() => expect(container.querySelector('form')).toHaveAttribute('data-frame', 'A2'));
    expect(requestPhoneOtp).toHaveBeenCalledWith('+84901234567', undefined, expect.any(AbortSignal));
    expect(screen.getByText('090***567')).toBeInTheDocument();
    const otp = screen.getByLabelText('Mã xác minh gồm 6 chữ số');
    await waitFor(() => expect(otp).toHaveFocus());
    expect(otp).toHaveAttribute('autocomplete', 'one-time-code');
    expect(container.querySelectorAll('input')).toHaveLength(1);
    const names = screen.getAllByRole('button').map((item) => item.textContent?.trim());
    expect(names).toEqual(['1 Chọn nơi nhận mã', '2 Xác minh OTP', 'Đổi số điện thoại', 'Gửi lại sau 60 giây', 'Xác minh và đăng nhập']);
    fireEvent.click(screen.getByRole('button', { name: /Chọn nơi nhận mã/ }));
    fireEvent.click(screen.getByRole('button', { name: /2 Xác minh OTP/ }));
    expect(screen.getByText('090***567')).toBeInTheDocument();
    expect(requestPhoneOtp).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole('button', { name: 'Đổi số điện thoại' }));
    expect(container.querySelector('form')).toHaveAttribute('data-frame', 'A1');
    expect(screen.getByLabelText('Số điện thoại')).toHaveValue('090 123 4567');
    expect(screen.getByLabelText('Số điện thoại')).toHaveFocus();
  });
});
