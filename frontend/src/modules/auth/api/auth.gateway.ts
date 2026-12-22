import { ApiError, ApiUnavailableError, apiRequest, hasAccessToken, readApiData, setAccessToken, validateContractData, type AccessTokenRenewal } from '@/shared/api';
import { env } from '@/shared/config';
import type { AuthSession } from '../model/roles';

export type PhoneChallenge = { id: string; expiresAt: number; resendAfterSeconds: number };
type Login = { session: AuthSession; token: string; renewal?: AccessTokenRenewal };
type IssuedLogin = Login & { expiresIn: number };
const cookieRequest = { credentials: 'include', headers: { 'X-GSM-Web-Session': '1' } } as const;

export interface AuthGateway {
  getSession(signal: AbortSignal): Promise<AuthSession | null>;
  signOut(): Promise<void>;
  login?(email: string, password: string, signal: AbortSignal): Promise<Login>;
  requestEmailOtp?(email: string, signal: AbortSignal): Promise<PhoneChallenge>;
  requestPhoneOtp?(phoneNumber: string, recaptchaToken: string | undefined, signal: AbortSignal): Promise<PhoneChallenge>;
  verifyPhoneOtp?(challengeId: string, code: string, signal: AbortSignal): Promise<Login>;
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new ApiError('Phản hồi đăng nhập không hợp lệ.');
  return value as Record<string, unknown>;
}

export function parseUser(value: unknown): AuthSession {
  const user = record(value);
  if (typeof user.user_id !== 'string' || !user.user_id || typeof user.display_name !== 'string' ||
      (user.role !== 'CUSTOMER' && user.role !== 'OPERATOR')) throw new ApiError('Thông tin tài khoản không hợp lệ.');
  return { user: { id: user.user_id, displayName: user.display_name,
    ...(typeof user.avatar_url === 'string' ? { avatarUrl: user.avatar_url } : {}) },
    roles: [user.role === 'CUSTOMER' ? 'customer' : 'operator'], source: 'backend' };
}

function parseLogin(value: unknown): IssuedLogin {
  const data = validateContractData('LoginResult', readApiData(value));
  if (typeof data.access_token !== 'string' || data.access_token.length < 20 || data.token_type !== 'Bearer' ||
      typeof data.expires_in !== 'number' || data.expires_in <= 0 || data.expires_in > 900) {
    throw new ApiError('Phiên đăng nhập không hợp lệ.');
  }
  return { session: parseUser(data.user), token: data.access_token, expiresIn: data.expires_in };
}

async function requestOtp(json: Record<string, string | undefined>, signal: AbortSignal): Promise<PhoneChallenge> {
  const response = await apiRequest('/api/v1/auth/otp/request', { method: 'POST', json, signal, useAccessToken: false });
  const data = validateContractData('PhoneOtpChallenge', readApiData(response));
  return { id: String(data.challenge_id), expiresAt: Date.parse(String(data.expires_at)), resendAfterSeconds: Number(data.resend_after_s) };
}

async function restoreWebSession(signal?: AbortSignal): Promise<IssuedLogin> {
  return parseLogin(await apiRequest('/api/v1/auth/session', {
    ...cookieRequest, method: 'POST', signal, useAccessToken: false,
  }));
}

function webRenewal(login: IssuedLogin): AccessTokenRenewal {
  return {
    expiresIn: login.expiresIn,
    async renew() {
      try {
        const restored = await restoreWebSession();
        if (restored.session.user.id !== login.session.user.id
          || restored.session.roles[0] !== login.session.roles[0]) return null;
        return { token: restored.token, expiresIn: restored.expiresIn };
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
  };
}

async function loginRequest(path: string, json: Record<string, string>, signal: AbortSignal): Promise<Login> {
  const result = parseLogin(await apiRequest(path, {
    ...(env.webSessions ? cookieRequest : {}), method: 'POST', json, signal, useAccessToken: false,
  }));
  if (!env.webSessions) return result;
  // Verify that the browser accepted the cookie before claiming login can survive reload.
  let restored: IssuedLogin;
  try {
    restored = await restoreWebSession(signal);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      throw new ApiError('Trình duyệt chưa lưu được phiên đăng nhập.', 401, 'WEB_SESSION_COOKIE_UNAVAILABLE');
    }
    throw error;
  }
  if (restored.session.user.id !== result.session.user.id) throw new ApiUnavailableError('Phiên đăng nhập đã thay đổi. Vui lòng thử lại.');
  return { ...restored, renewal: webRenewal(restored) };
}

export const realAuthGateway: AuthGateway = {
  async getSession(signal) {
    try {
      let restored: IssuedLogin | null = null;
      if (!hasAccessToken()) {
        if (!env.webSessions) return null;
        restored = await restoreWebSession(signal);
      }
      const response = await apiRequest('/api/v1/auth/me', restored ? {
        signal, headers: { Authorization: `Bearer ${restored.token}` }, useAccessToken: false,
      } : { signal });
      const user = parseUser(validateContractData('User', readApiData(response)));
      if (restored && !signal.aborted) setAccessToken(restored.token, webRenewal(restored));
      return user;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  },
  async signOut() {
    if (env.webSessions) await apiRequest('/api/v1/auth/session', { ...cookieRequest, method: 'DELETE', renewAccessToken: false });
    setAccessToken(null);
  },
  async login(email, password, signal) {
    return loginRequest('/api/v1/auth/login', { email, password }, signal);
  },
  requestEmailOtp(email, signal) {
    return requestOtp({ channel: 'email', email }, signal);
  },
  requestPhoneOtp(phoneNumber, recaptchaToken, signal) {
    return requestOtp({ phone_number: phoneNumber, recaptcha_token: recaptchaToken }, signal);
  },
  async verifyPhoneOtp(challengeId, code, signal) {
    return loginRequest('/api/v1/auth/otp/verify', { challenge_id: challengeId, code }, signal);
  },
};

export const unavailableAuthGateway: AuthGateway = {
  getSession() {
    return Promise.reject(new ApiUnavailableError('Backend chưa tích hợp xác thực người dùng.'));
  },
  signOut() {
    return Promise.reject(new ApiUnavailableError('Backend chưa tích hợp đăng xuất.'));
  },
};
