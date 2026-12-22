import { useFeedback } from '@/shared/ui/feedback/feedback-context';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { ApiUnavailableError, setAccessToken, subscribeUnauthorized } from '@/shared/api';
import { unavailableAuthGateway, type AuthGateway } from '../api/auth.gateway';
import { AuthContext, type AuthStatus } from './auth-context';
import type { AuthSession, Role } from './roles';

type Props = { children: ReactNode; demo: boolean; gateway?: AuthGateway };
type State = { status: AuthStatus; session: AuthSession | null; error: string | null };

export function AuthProvider({ children, demo, gateway = unavailableAuthGateway }: Props) {
  const [state, setState] = useState<State>({
    status: demo ? 'anonymous' : 'loading', session: null, error: null,
  });
  const [revision, setRevision] = useState(0);
  const operationVersion = useRef(0);
  const sessionRequest = useRef<AbortController | null>(null);
  const mounted = useRef(false);

  const invalidatePendingSession = useCallback(() => {
    operationVersion.current += 1;
    sessionRequest.current?.abort();
    sessionRequest.current = null;
    return operationVersion.current;
  }, []);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      invalidatePendingSession();
    };
  }, [invalidatePendingSession]);

  useEffect(() => subscribeUnauthorized(() => {
    if (demo) return;
    invalidatePendingSession();
    setState({ status: 'anonymous', session: null, error: 'Phiên đã hết hạn. Vui lòng đăng nhập lại.' });
  }), [demo, invalidatePendingSession]);

  useEffect(() => {
    if (demo) return;
    const controller = new AbortController();
    const operation = ++operationVersion.current;
    sessionRequest.current = controller;
    const isCurrent = () => mounted.current && operation === operationVersion.current && !controller.signal.aborted;
    gateway.getSession(controller.signal).then((session) => {
      if (isCurrent()) {
        setState({ status: session ? 'authenticated' : 'anonymous', session, error: null });
      }
    }).catch((error: unknown) => {
      if (isCurrent()) {
        setState({
          status: error instanceof ApiUnavailableError ? 'unavailable' : 'error',
          session: null,
          error: error instanceof ApiUnavailableError
            ? error.message
            : 'Không thể kiểm tra phiên đăng nhập. Vui lòng thử lại.',
        });
      }
    });
    return () => {
      controller.abort();
      if (sessionRequest.current === controller) sessionRequest.current = null;
    };
  }, [demo, gateway, revision]);

  const signInDemo = useCallback((role: Role) => {
    if (!demo) throw new Error('Demo identities are disabled outside development demo mode.');
    invalidatePendingSession();
    setState({
      status: 'authenticated', error: null,
      session: {
        user: { id: `demo-${role}`, displayName: role === 'customer' ? 'Khách trải nghiệm' : 'Tổng đài viên mẫu' },
        roles: [role], source: 'demo',
      },
    });
  }, [demo, invalidatePendingSession]);

  const signIn = useCallback(async (email: string, password: string) => {
    if (demo || !gateway.login) throw new Error('Đăng nhập chưa khả dụng.');
    const operation = invalidatePendingSession();
    setAccessToken(null);
    const controller = new AbortController();
    sessionRequest.current = controller;
    setState({ status: 'loading', session: null, error: null });
    try {
      const result = await gateway.login(email, password, controller.signal);
      if (!mounted.current || operation !== operationVersion.current) return null;
      setAccessToken(result.token, result.renewal);
      setState({ status: 'authenticated', session: result.session, error: null });
      return result.session;
    } catch (error) {
      if (mounted.current && operation === operationVersion.current) {
        setState({ status: 'anonymous', session: null, error: 'Không thể đăng nhập. Kiểm tra thông tin hoặc kết nối rồi thử lại.' });
      }
      throw error;
    }
  }, [demo, gateway, invalidatePendingSession]);

  const publishFeedback = useFeedback();
  const signOut = useCallback(async () => {
    const operation = invalidatePendingSession();
    try {
      if (!demo) await gateway.signOut();
      if (!mounted.current || operation !== operationVersion.current) return;
      setState({ status: 'anonymous', session: null, error: null });
      if (!demo) publishFeedback('Đăng xuất thành công');
    } catch {
      if (!mounted.current || operation !== operationVersion.current) return;
      setState((previous) => ({
        ...previous,
        status: previous.session ? 'authenticated' : 'error',
        error: 'Đăng xuất chưa được xác nhận. Vui lòng thử lại.',
      }));
    }
  }, [demo, gateway, invalidatePendingSession, publishFeedback]);

  const requestPhoneOtp = useCallback((phoneNumber: string, recaptchaToken: string | undefined, signal: AbortSignal) => {
    if (demo || !gateway.requestPhoneOtp) throw new ApiUnavailableError('Đăng nhập qua điện thoại chưa sẵn sàng.');
    return gateway.requestPhoneOtp(phoneNumber, recaptchaToken, signal);
  }, [demo, gateway]);

  const requestEmailOtp = useCallback((email: string, signal: AbortSignal) => {
    if (demo || !gateway.requestEmailOtp) throw new ApiUnavailableError('Đăng nhập qua email chưa sẵn sàng.');
    return gateway.requestEmailOtp(email, signal);
  }, [demo, gateway]);

  const verifyPhoneOtp = useCallback(async (challengeId: string, code: string) => {
    if (demo || !gateway.verifyPhoneOtp) throw new ApiUnavailableError('Xác minh mã đăng nhập chưa sẵn sàng.');
    const operation = invalidatePendingSession();
    setAccessToken(null);
    const controller = new AbortController();
    sessionRequest.current = controller;
    setState({ status: 'loading', session: null, error: null });
    let tokenInstalled = false;
    try {
      const result = await gateway.verifyPhoneOtp(challengeId, code, controller.signal);
      if (!mounted.current || operation !== operationVersion.current) return null;
      setAccessToken(result.token, result.renewal);
      tokenInstalled = true;
      const session = await gateway.getSession(controller.signal);
      if (!mounted.current || operation !== operationVersion.current) return null;
      if (!session) throw new ApiUnavailableError('Không thể xác lập phiên đăng nhập.');
      setState({ status: 'authenticated', session, error: null });
      return session;
    } catch (error) {
      if (mounted.current && operation === operationVersion.current) {
        if (tokenInstalled) setAccessToken(null);
        setState({ status: 'anonymous', session: null, error: null });
      }
      throw error;
    } finally {
      if (sessionRequest.current === controller) sessionRequest.current = null;
    }
  }, [demo, gateway, invalidatePendingSession]);

  const reloadSession = useCallback(() => {
    if (demo) return;
    invalidatePendingSession();
    setState({ status: 'loading', session: null, error: null });
    setRevision((value) => value + 1);
  }, [demo, invalidatePendingSession]);

  const applyProfile = useCallback((user: AuthSession['user']) => {
    setState((current) => current.session?.user.id === user.id
      ? { ...current, session: { ...current.session, user } } : current);
  }, []);

  const value = useMemo(() => ({ ...state, demo, signInDemo, signIn, requestPhoneOtp, requestEmailOtp, verifyPhoneOtp, signOut, reloadSession, applyProfile }),
    [state, demo, signInDemo, signIn, requestPhoneOtp, requestEmailOtp, verifyPhoneOtp, signOut, reloadSession, applyProfile]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
