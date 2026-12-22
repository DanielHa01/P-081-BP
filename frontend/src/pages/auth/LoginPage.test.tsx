import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { LoginPage } from './LoginPage';

vi.mock('@/shared/config', () => ({ env: { apiBaseUrl: '' } }));
vi.mock('@/shared/theme/ThemeControl', () => ({ ThemeSwitch: () => null }));
vi.mock('@/modules/auth/model/useAuth', () => ({
  useAuth: () => ({ session: null, error: null, status: 'idle' }),
}));

describe('public login', () => {
  it('offers email even with a saved phone challenge and shows email help', () => {
    sessionStorage.setItem('gsm08.login.otp', JSON.stringify({
      channel: 'phone', id: '00000000-0000-4000-8000-000000000001',
      expiresAt: Date.now() + 60000, resendAt: Date.now(),
    }));
    try {
      render(<MemoryRouter><LoginPage /></MemoryRouter>);
      expect(screen.getByLabelText('Địa chỉ email')).toHaveAttribute('type', 'email');
      expect(screen.queryByRole('radio', { name: 'SMS' })).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Cần trợ giúp?' }));
      expect(screen.queryByText(/SMS|Firebase Auth Emulator/)).toBeNull();
    } finally {
      sessionStorage.removeItem('gsm08.login.otp');
    }
  });
});
