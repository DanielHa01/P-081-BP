import { createContext } from 'react';
import type { AuthSession, Role } from './roles';
import type { PhoneChallenge } from '../api/auth.gateway';

export type AuthStatus = 'loading' | 'anonymous' | 'authenticated' | 'unavailable' | 'error';

export type AuthContextValue = {
  status: AuthStatus;
  session: AuthSession | null;
  error: string | null;
  demo: boolean;
  signInDemo: (role: Role) => void;
  signIn: (email: string, password: string) => Promise<AuthSession | null>;
  requestPhoneOtp: (phoneNumber: string, recaptchaToken: string | undefined, signal: AbortSignal) => Promise<PhoneChallenge>;
  requestEmailOtp: (email: string, signal: AbortSignal) => Promise<PhoneChallenge>;
  verifyPhoneOtp: (challengeId: string, code: string) => Promise<AuthSession | null>;
  signOut: () => Promise<void>;
  applyProfile: (user: AuthSession['user']) => void;
  reloadSession: () => void;
};

export const AuthContext = createContext<AuthContextValue | null>(null);
