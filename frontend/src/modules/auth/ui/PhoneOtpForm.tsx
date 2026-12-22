import { useEffect, useLayoutEffect, useRef, useState, type ClipboardEvent, type FormEvent } from 'react';
import { AnimatePresence, motion, useIsPresent, useReducedMotion } from 'framer-motion';
import { ApiError } from '@/shared/api';
import { MotionSpinner } from '@/shared/motion/MotionSpinner';
import { buttonPressMotion, slideVariants } from '@/shared/motion/movie-motion';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { useAuth } from '../model/useAuth';
import type { AuthSession } from '../model/roles';
import type { PhoneChallenge } from '../api/auth.gateway';
import { createPhoneVerifier } from './firebase-verifier';

type PendingAction = 'send' | 'resend' | 'verify';
type Channel = 'email' | 'phone';
type PhoneMode = 'DISABLED' | 'EMULATOR' | 'FIREBASE' | null;
type SavedChallenge = { id: string; expiresAt: number; resendAt: number; channel: Channel };
const challengeKey = 'gsm08.login.otp';

function readChallenge(): SavedChallenge | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(challengeKey) ?? 'null') as SavedChallenge | null;
    if (saved && /^[a-f0-9-]{36}$/i.test(saved.id) && (saved.channel === 'email' || saved.channel === 'phone') &&
        Number.isFinite(saved.expiresAt) && Number.isFinite(saved.resendAt) && saved.expiresAt > Date.now()) {
      return { id: saved.id, expiresAt: saved.expiresAt, resendAt: saved.resendAt, channel: saved.channel };
    }
  } catch { /* Storage is optional. */ }
  return null;
}

function saveChallenge(value: SavedChallenge | null) {
  try {
    if (value) sessionStorage.setItem(challengeKey, JSON.stringify(value));
    else sessionStorage.removeItem(challengeKey);
  } catch { /* Login still works with storage blocked. */ }
}

function otpError(error: unknown, verifying: boolean) {
  if (error instanceof ApiError) {
    if (error.code === 'WEB_SESSION_COOKIE_UNAVAILABLE') return 'Trình duyệt chưa lưu được phiên. Hãy bật cookie cho trang này và yêu cầu mã mới.';
    if (error.code === 'WEB_SESSION_ORIGIN_DENIED') return 'Trang hiện tại chưa được phép mở phiên. Hãy mở đúng địa chỉ đăng nhập.';
    if (error.code === 'INVALID_EMAIL') return 'Kiểm tra lại địa chỉ email.';
    if (error.code === 'SMS_NOT_ENABLED') return 'SMS chưa mở. Bạn có thể đăng nhập bằng email.';
    if (error.code === 'EMAIL_OTP_UNAVAILABLE') return 'Dịch vụ mã qua email đang gián đoạn. Vui lòng thử lại sau.';
    if (error.code === 'OTP_RESTART_REQUIRED') return 'Chưa mở được phiên. Hãy yêu cầu mã mới khi hết thời gian chờ.';
    if (error.code === 'OTP_INVALID') return 'Mã chưa đúng. Kiểm tra mã mới nhất và thử lại.';
    if (error.code === 'OTP_EXPIRED') return 'Mã đã hết hạn hoặc đã được dùng. Hãy yêu cầu mã mới.';
    if (error.code === 'OTP_ATTEMPTS_EXHAUSTED') return 'Đã hết lượt nhập mã này. Hãy yêu cầu mã mới.';
    if (error.code === 'SMS_BUDGET_REACHED') return 'Dịch vụ đã hết lượt gửi SMS. Vui lòng thử lại sau.';
    if (error.code === 'OTP_SUPERSEDED') return 'Mã này đã được thay thế. Hãy yêu cầu mã mới.';
    if (error.code === 'PHONE_AUTH_UNAVAILABLE') return 'Dịch vụ xác minh điện thoại đang gián đoạn. Vui lòng thử lại sau.';
    if (error.code?.startsWith('APP_VERIFICATION_')) return 'Chưa xác minh được thiết bị. Vui lòng kiểm tra reCAPTCHA và thử lại.';
    if (error.status === 429) return 'Đã vượt giới hạn yêu cầu. Vui lòng đợi trước khi thử lại.';
    if (error.status === 401 && verifying) return 'Mã không hợp lệ, đã hết hạn hoặc hết lượt thử. Kiểm tra mã mới nhất hoặc gửi lại.';
  }
  return verifying ? 'Không thể xác minh mã lúc này. Hãy kiểm tra kết nối hoặc yêu cầu mã mới.'
    : 'Chưa gửi được mã. Hãy kiểm tra kết nối và thử lại sau.';
}

function StepHeading({ checking, direction }: { checking: boolean; direction: number }) {
  const present = useIsPresent();
  const reduced = useReducedMotion();
  return <motion.div className="auth-step-heading" data-exiting={!present || undefined} aria-hidden={!present || undefined}
    custom={direction} variants={slideVariants} initial={reduced ? false : 'enter'}
    animate="center" exit={reduced ? undefined : 'exit'}>
    <h1>{checking ? 'Xác minh mã OTP' : 'Đăng nhập tài khoản'}</h1>
    <p>{checking ? 'Nhập mã 6 chữ số mới nhất bạn nhận được.' : 'Đặt xe qua giọng nói hoặc tự nhập hành trình.'}</p>
  </motion.div>;
}

export function PhoneOtpForm({ onAuthenticated, onCodeSent, phoneMode = 'DISABLED' }: {
  onAuthenticated: (session: AuthSession) => void;
  onCodeSent?: (message: string) => boolean;
  phoneMode?: PhoneMode;
}) {
  const { requestEmailOtp, requestPhoneOtp, verifyPhoneOtp, status } = useAuth();
  const phoneEnabled = phoneMode === 'EMULATOR' || phoneMode === 'FIREBASE';
  const [restored] = useState(() => {
    const saved = readChallenge();
    return saved?.channel === 'phone' && !phoneEnabled ? null : saved;
  });
  const [channel, setChannel] = useState<Channel>(restored?.channel ?? 'email');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [activeCell, setActiveCell] = useState<number | null>(null);
  const [challenge, setChallenge] = useState<Pick<PhoneChallenge, 'id' | 'expiresAt'> | null>(restored);
  const [cooldown, setCooldown] = useState<{ destination: string; until: number } | null>(restored ? { destination: '', until: restored.resendAt } : null);
  const [verifyAfter, setVerifyAfter] = useState(0);
  const [replaceCode, setReplaceCode] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [busy, setBusy] = useState<PendingAction | null>(null);
  const [error, setError] = useState('');
  const [destinationError, setDestinationError] = useState('');
  const [invalidCode, setInvalidCode] = useState(false);
  const [notice, setNotice] = useState('');
  const pendingSend = useRef<AbortController | null>(null);
  const pendingVerify = useRef(false);
  const captcha = useRef<HTMLDivElement>(null);
  const destinationField = useRef<HTMLInputElement>(null);
  const otpField = useRef<HTMLInputElement>(null);
  const returnFocus = useRef(false);
  const reduced = useReducedMotion();
  const digits = phone.replace(/[\s.-]/g, '');
  const number = digits.startsWith('+84') ? digits : '+84' + digits.replace(/^0/, '');
  const phoneValid = /^\+84[35789]\d{8}$/.test(number);
  const byPhone = channel === 'phone';
  const emulator = phoneMode === 'EMULATOR';
  const address = email.trim();
  const emailValid = /^[^\s@]+@[a-z\d-]+(?:\.[a-z\d-]+)+$/i.test(address) && /^[\x21-\x7e]+$/.test(address);
  const destination = byPhone ? (phone ? number : '') : address.toLowerCase();
  const destinationValid = byPhone ? phoneEnabled && phoneValid : emailValid;
  const destinationLabel = byPhone ? 'số điện thoại' : 'email';
  const expiresAt = challenge?.expiresAt ?? 0;
  const resendIn = cooldown?.destination === destination ? Math.max(0, Math.ceil((cooldown.until - now) / 1000)) : 0;
  const verifyIn = Math.max(0, Math.ceil((verifyAfter - now) / 1000));
  const resendLabel = resendIn > 60 ? `Gửi lại sau ${Math.ceil(resendIn / 60)} phút` : `Gửi lại sau ${resendIn} giây`;
  const expired = !!challenge && expiresAt <= now;
  const local = '0' + number.slice(3);
  const masked = !destination ? 'Đã gửi mã' : byPhone ? local.slice(0, 3) + '***' + local.slice(-3) :
    `${address.slice(0, 1)}***@${address.split('@').at(-1)}`;
  const [checking, setChecking] = useState(!!restored);
  const rateLimitMessage = 'Yêu cầu mã đang bị giới hạn. Hãy thử lại khi hết thời gian chờ.';
  const feedbackError = destinationError || ((expired && invalidCode) || (error === rateLimitMessage && !resendIn) ? '' : error);
  const direction = checking ? 1 : -1;
  const controlsBusy = !!busy || status === 'loading';
  const disabled = controlsBusy || (checking
    ? !challenge || expired || replaceCode || verifyIn > 0 || code.length !== 6 || (byPhone && !phoneEnabled)
    : !destinationValid || resendIn > 0);
  const nextLabel = busy === 'verify' ? 'Đang xác minh…'
    : busy === 'send' ? 'Đang gửi mã…'
    : checking ? 'Xác minh và đăng nhập'
    : resendIn ? resendLabel : 'Nhận mã OTP';

  function changeDestination() {
    if (pendingSend.current || pendingVerify.current) return;
    returnFocus.current = true;
    setChecking(false);
    setChallenge(null);
    setCode('');
    setError('');
    setDestinationError('');
    setInvalidCode(false);
    setReplaceCode(false);
    setVerifyAfter(0);
    setNotice('');
    saveChallenge(null);
  }

  useEffect(() => () => pendingSend.current?.abort(), []);
  useEffect(() => {
    const until = Math.max(expiresAt, cooldown?.until ?? 0, verifyAfter);
    if (until <= now) return;
    const timer = setTimeout(() => setNow(Date.now()), Math.min(1000, until - now));
    return () => clearTimeout(timer);
  }, [cooldown, expiresAt, now, verifyAfter]);
  useLayoutEffect(() => {
    if (checking) otpField.current?.focus();
    else if (returnFocus.current) {
      returnFocus.current = false;
      destinationField.current?.focus();
    }
  }, [checking, challenge]);

  async function send() {
    if (controlsBusy || pendingSend.current || pendingVerify.current || !destinationValid ||
        (cooldown?.destination === destination && cooldown.until > Date.now())) return;
    const controller = new AbortController();
    pendingSend.current = controller;
    setBusy(challenge ? 'resend' : 'send');
    setError('');
    setDestinationError('');
    setInvalidCode(false);
    setNotice('');
    let verifier: Awaited<ReturnType<typeof createPhoneVerifier>>;
    const clearVerifier = () => { verifier?.clear(); verifier = undefined; };
    controller.signal.addEventListener('abort', clearVerifier, { once: true });
    try {
      let result: PhoneChallenge;
      if (byPhone) {
        if (!captcha.current) return;
        verifier = emulator ? undefined : await createPhoneVerifier(captcha.current);
        if (controller.signal.aborted) return;
        const token = await verifier?.verify();
        if (controller.signal.aborted) return;
        result = await requestPhoneOtp(number, token, controller.signal);
      } else {
        result = await requestEmailOtp(address, controller.signal);
      }
      if (controller.signal.aborted) return;
      const sentAt = Date.now();
      const resendAt = sentAt + result.resendAfterSeconds * 1000;
      setNow(sentAt);
      setCooldown({ destination, until: resendAt });
      setChallenge(result);
      setChecking(true);
      setReplaceCode(false);
      setCode('');
      saveChallenge({ id: result.id, expiresAt: result.expiresAt, channel, resendAt });
      const message = byPhone && emulator ? 'Mã thử nghiệm đã được tạo trong Firebase Auth Emulator.'
        : challenge ? 'Đã gửi lại mã OTP.' : 'Đã gửi mã OTP.';
      if (onCodeSent?.(message) !== true) {
        setNotice(byPhone && emulator ? message : 'Mã đã được gửi. Hãy dùng mã mới nhất.');
      }
    } catch (reason) {
      if (controller.signal.aborted) return;
      if (reason instanceof ApiError && reason.code === 'OTP_RATE_LIMITED') {
        const limitedAt = Date.now();
        setNow(limitedAt);
        const resendAt = limitedAt + (reason.retryAfterSeconds ?? 60) * 1000;
        setCooldown({ destination, until: resendAt });
        if (challenge) saveChallenge({ ...challenge, channel, resendAt });
        setError(rateLimitMessage);
      } else if (reason instanceof ApiError && reason.code === 'INVALID_EMAIL' && !challenge) {
        setDestinationError(otpError(reason, false));
        destinationField.current?.focus({ preventScroll: true });
      } else {
        setError(otpError(reason, false));
      }
    } finally {
      clearVerifier();
      if (!controller.signal.aborted) setBusy(null);
      if (pendingSend.current === controller) pendingSend.current = null;
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (disabled) return;
    if (!checking) { await send(); return; }
    if (!challenge) return;
    if (pendingSend.current || pendingVerify.current || !/^\d{6}$/.test(code) || challenge.expiresAt <= Date.now()) return;
    pendingVerify.current = true;
    setError('');
    setInvalidCode(false);
    setNotice('');
    setBusy('verify');
    try {
      const session = await verifyPhoneOtp(challenge.id, code);
      if (session) {
        saveChallenge(null);
        setCode('');
        onAuthenticated(session);
      }
    } catch (reason) {
      if (reason instanceof ApiError) {
        setInvalidCode(reason.status === 401 || reason.code === 'OTP_SUPERSEDED');
        if (reason.code === 'OTP_INVALID' || reason.code === 'UNAUTHORIZED') {
          otpField.current?.focus({ preventScroll: true });
          otpField.current?.select();
        }
        if (['OTP_EXPIRED', 'OTP_ATTEMPTS_EXHAUSTED', 'OTP_SUPERSEDED', 'OTP_RESTART_REQUIRED', 'WEB_SESSION_COOKIE_UNAVAILABLE'].includes(reason.code ?? '')) {
          setReplaceCode(true);
          saveChallenge(null);
        }
        if (reason.status === 429) {
          const limitedAt = Date.now();
          setNow(limitedAt);
          setVerifyAfter(limitedAt + (reason.retryAfterSeconds ?? 60) * 1000);
        }
      }
      setError(otpError(reason, true));
    } finally {
      pendingVerify.current = false;
      setBusy(null);
    }
  }

  function syncCell(input: HTMLInputElement) {
    setActiveCell(Math.min(5, input.selectionStart ?? 0));
  }

  function switchChannel(value: Channel) {
    if (challenge) changeDestination();
    setChannel(value);
    setError('');
    setDestinationError('');
  }

  function editCode(value: string, caret: number) {
    setCode(value);
    setActiveCell(Math.min(5, caret));
    if (invalidCode) { setError(''); setInvalidCode(false); }
  }

  function pasteCode(event: ClipboardEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    if (input.readOnly) return;
    event.preventDefault();
    const pasted = event.clipboardData.getData('text').replace(/\D/g, '');
    if (!pasted) return;
    const start = pasted.length >= 6 ? 0 : input.selectionStart ?? code.length;
    const end = pasted.length >= 6 ? code.length : input.selectionEnd ?? start;
    const value = (code.slice(0, start) + pasted + code.slice(end)).slice(0, 6);
    const caret = Math.min(start + pasted.length, value.length);
    input.value = value;
    input.setSelectionRange(caret, caret);
    editCode(value, caret);
  }

  return <form className="stack phone-auth-form" data-frame={checking ? 'A2' : 'A1'} noValidate onSubmit={(event) => { void submit(event); }}>
    <ol className="auth-steps" data-step={checking ? '2' : '1'} aria-label="Bước đăng nhập">
      <li aria-current={checking ? undefined : 'step'}><button type="button" disabled={controlsBusy} onClick={() => { returnFocus.current = true; setChecking(false); }}><b>1</b> Chọn nơi nhận mã</button></li>
      <li aria-current={checking ? 'step' : undefined}><button type="button" disabled={controlsBusy} onClick={() => setChecking(true)}><b>2</b> Xác minh OTP</button></li>
    </ol>
    <span className="auth-identity">TỔNG ĐÀI ĐẶT XE AI · GSM-08</span>
    <div className="auth-heading-stage">
      <AnimatePresence initial={false} custom={direction}>
        <StepHeading key={checking ? 'otp' : 'phone'} checking={checking} direction={direction} />
      </AnimatePresence>
    </div>
    <div className="auth-accent" aria-hidden="true"><i /><i /><i /></div>
    {checking && !challenge ? <p className="notice otp-notice">Hãy chọn nơi nhận mã và gửi yêu cầu OTP trước khi xác minh.</p> : checking ? <>
      <div className="masked-phone-row"><span aria-hidden="true"><DesktopIcon name={byPhone ? 'call' : 'shield'} size={20} /></span>
        <p><small>{byPhone ? 'SỐ ĐIỆN THOẠI XÁC MINH' : 'EMAIL XÁC MINH'}</small><strong>{masked}</strong></p>
        <button type="button" className="button button-ghost" disabled={controlsBusy} onClick={changeDestination}>Đổi {destinationLabel}</button>
      </div>
      <label className="auth-field-label" htmlFor="login-otp">Mã xác minh gồm 6 chữ số</label>
      <div className="otp-entry">
        <div className="otp-cells" aria-hidden="true">{Array.from({ length: 6 }, (_, index) =>
          <span key={index} data-filled={index < code.length} data-active={index === activeCell}>{code[index] ?? '·'}</span>)}</div>
        <input id="login-otp" ref={otpField} type="text" inputMode="numeric" autoComplete="one-time-code" value={code}
          aria-invalid={invalidCode || expired || undefined} aria-describedby="auth-feedback"
          readOnly={controlsBusy || replaceCode || expired} onFocus={(event) => syncCell(event.currentTarget)} onBlur={() => setActiveCell(null)}
          onSelect={(event) => syncCell(event.currentTarget)} onPaste={pasteCode}
          onChange={(event) => {
            const input = event.currentTarget;
            const value = input.value.replace(/\D/g, '').slice(0, 6);
            const caret = input.value.slice(0, input.selectionStart ?? input.value.length).replace(/\D/g, '').length;
            editCode(value, caret);
          }} />
      </div>
      <div className="otp-actions resend-row"><span>Chưa nhận được mã?</span>
        <button type="button" className="button button-ghost" disabled={controlsBusy || resendIn > 0 || (byPhone && !phoneEnabled)}
          onClick={() => { if (destination) void send(); else changeDestination(); }}>
          {busy === 'resend' && <MotionSpinner />}
          {busy === 'resend' ? 'Đang gửi lại…' : resendIn ? resendLabel : destination ? 'Gửi lại mã' : `Nhập lại ${destinationLabel}`}
        </button>
      </div>
    </> : <>
      <fieldset className="auth-channels" disabled={controlsBusy}>
        <legend className="sr-only">Cách nhận mã</legend>
        <label><input type="radio" name="login-channel" checked={!byPhone} onChange={() => switchChannel('email')} /> Email</label>
        {phoneEnabled && <label><input type="radio" name="login-channel" checked={byPhone}
          onChange={() => switchChannel('phone')} /> SMS</label>}
      </fieldset>
      <label className="auth-field-label" htmlFor="login-destination">{byPhone ? 'Số điện thoại' : 'Địa chỉ email'}</label>
      <div className="phone-entry" data-valid={destinationValid} data-invalid={!!destinationError}>
        {byPhone && <span aria-hidden="true"><b>VN</b> +84</span>}
        <input ref={destinationField} id="login-destination" key={channel} type={byPhone ? 'tel' : 'email'}
          autoComplete={byPhone ? 'tel' : 'email'} inputMode={byPhone ? 'tel' : 'email'} maxLength={byPhone ? 20 : 254}
          placeholder={byPhone ? 'Nhập số điện thoại' : 'Nhập địa chỉ email'} readOnly={controlsBusy}
          aria-invalid={!!destinationError || undefined} aria-describedby="auth-feedback"
          onBlur={() => {
            if (destination && !(byPhone ? phoneValid : emailValid)) {
              setDestinationError(byPhone ? 'Kiểm tra lại số điện thoại.' : 'Kiểm tra lại địa chỉ email.');
            }
          }}
          value={byPhone ? phone : email} onChange={(event) => {
            if (challenge) changeDestination();
            if (byPhone) setPhone(event.target.value);
            else setEmail(event.target.value);
            setError('');
            setDestinationError('');
          }} />
        {destinationValid && <DesktopIcon name="check" />}
      </div>
      <p className="notice otp-notice otp-explanation"><span className="otp-icon" aria-hidden="true"><DesktopIcon name="shield" /></span><span><strong>Mã OTP bảo mật</strong><br />{byPhone && emulator ? 'Môi trường kiểm thử dùng mã từ Firebase Auth Emulator.' : byPhone ? 'Mã 6 chữ số sẽ được gửi qua SMS.' : 'Mã 6 chữ số sẽ được gửi vào email của bạn.'}</span></p>
    </>}
    <motion.button className="button button-primary auth-submit" type="submit" disabled={disabled} aria-busy={busy === 'send' || busy === 'verify'}
      {...(disabled || reduced ? {} : buttonPressMotion)}>
      {busy === 'send' || busy === 'verify' ? <MotionSpinner /> : <DesktopIcon name={checking ? 'shield' : 'send'} />}
      <span>{nextLabel}</span>
    </motion.button>
    <div id="auth-feedback" className="auth-feedback">
      {feedbackError ? <p role="alert" className="error-message">{feedbackError}{verifyIn > 0 && ' Bạn có thể xác minh lại khi hết thời gian chờ.'}</p>
        : <p role="status">{expired ? 'Mã đã hết hạn. Vui lòng gửi lại.' : notice ||
          (!checking && resendIn > 0 ? 'Vui lòng chờ trước khi yêu cầu mã mới.' : '')}</p>}
    </div>
    <div ref={captcha} className="auth-captcha" />
    <p className="auth-security"><DesktopIcon name="shield" size={16} />Giữ kín mã đăng nhập của bạn.</p>
  </form>;
}
