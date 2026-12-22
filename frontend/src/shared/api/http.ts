import { env } from '@/shared/config';
import { ApiError } from './errors';
import { validateContractData } from './contract';

type TokenLifetime = { token: string; expiresIn: number };
export type AccessTokenRenewal = {
  expiresIn: number;
  renew: () => Promise<TokenLifetime | null>;
};
type Credential = {
  token: string;
  renewal?: AccessTokenRenewal;
  renewAt: number;
  renewAtWallClock: number;
  pending?: Promise<Credential>;
};
let access: Credential | null = null;
const unauthorizedListeners = new Set<() => void>();

/** Session credentials stay in memory and are cleared on logout. */
export function setAccessToken(token: string | null, renewal?: AccessTokenRenewal): void {
  const delay = renewal ? (renewal.expiresIn - Math.min(30, renewal.expiresIn / 2)) * 1000 : Infinity;
  access = token === null ? null : { token, renewal, renewAt: performance.now() + delay, renewAtWallClock: Date.now() + delay };
}

export function hasAccessToken(): boolean {
  return access !== null;
}

function discardCredential(credential: Credential) {
  if (access !== credential) return;
  access = null;
  for (const listener of unauthorizedListeners) listener();
}

function renewCredential(credential: Credential, renewal: AccessTokenRenewal): Promise<Credential> {
  credential.pending ??= renewal.renew().then((result) => {
    if (access !== credential) throw new ApiError('Phiên đăng nhập đã thay đổi.');
    if (!result) {
      discardCredential(credential);
      throw new ApiError('Phiên đã hết hạn. Vui lòng đăng nhập lại.', 401);
    }
    setAccessToken(result.token, { ...renewal, expiresIn: result.expiresIn });
    return access!;
  }).finally(() => { credential.pending = undefined; });
  return credential.pending;
}

export function subscribeUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);
  return () => { unauthorizedListeners.delete(listener); };
}

/** Validate the common success envelope before a gateway reads its payload. */
export function readApiData(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value) || !('data' in value) || !('meta' in value)) {
    throw new ApiError('Phản hồi API không hợp lệ.');
  }
  const { data, meta } = value;
  if (!data || typeof data !== 'object' || Array.isArray(data) || !meta || typeof meta !== 'object' || Array.isArray(meta) ||
      !('api_version' in meta) || meta.api_version !== '1.0' || !('trace_id' in meta) || typeof meta.trace_id !== 'string' ||
      !('server_time' in meta) || typeof meta.server_time !== 'string' || !Number.isFinite(Date.parse(meta.server_time))) {
    throw new ApiError('Phản hồi API không hợp lệ.');
  }
  validateContractData('Meta', meta as Record<string, unknown>);
  if ('kind' in data && data.kind === 'OPERATION') {
    const operation = data as Record<string, unknown>;
    if (typeof operation.idempotency_key !== 'string' || !operation.idempotency_key || typeof operation.operation !== 'string' ||
        !['PROCESSING', 'SUCCEEDED', 'FAILED', 'UNKNOWN'].includes(String(operation.status)) ||
        (operation.resource_id !== null && typeof operation.resource_id !== 'string') ||
        (operation.resource_type !== null && typeof operation.resource_type !== 'string') ||
        (operation.resource_url !== null && typeof operation.resource_url !== 'string') ||
        (operation.original_http_status !== null && typeof operation.original_http_status !== 'number') ||
        !Number.isInteger(operation.retry_after_s) || (operation.retry_after_s as number) < 0 || (operation.retry_after_s as number) > 60) {
      throw new ApiError('Trạng thái yêu cầu không hợp lệ.');
    }
  }
  return data as Record<string, unknown>;
}

export type ApiRequestOptions = Omit<RequestInit, 'body'> & {
  json?: unknown;
  timeoutMs?: number;
  useAccessToken?: boolean;
  renewAccessToken?: boolean;
  /** Best-effort telemetry must never be able to sign the user out: keep the credential on a 401. */
  keepCredentialOnUnauthorized?: boolean;
  onTiming?: (headers: Headers, elapsedMs: number) => void;
};

/** Renew before dispatch. Only safe reads can repeat after an authorization failure. */
export async function apiRequest(path: string, options: ApiRequestOptions = {}): Promise<unknown> {
  if (!path.startsWith('/') || path.startsWith('//')) throw new ApiError('API path không hợp lệ.');
  const {
    json, timeoutMs = 15_000, signal, useAccessToken = true, renewAccessToken = true,
    keepCredentialOnUnauthorized = false, onTiming, ...requestInit
  } = options;
  const controller = new AbortController();
  const abort = () => controller.abort(signal?.reason);
  if (signal?.aborted) abort();
  else signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(() => controller.abort(new DOMException('Request timed out', 'TimeoutError')), timeoutMs);
  const headers = new Headers(requestInit.headers);
  headers.set('Accept', 'application/json');
  let credential = useAccessToken && !headers.has('Authorization') ? access : null;
  let sentAt = 0;
  if (json !== undefined) headers.set('Content-Type', 'application/json');
  function send(current: Credential | null) {
    controller.signal.throwIfAborted();
    const outgoing = new Headers(headers);
    if (current) outgoing.set('Authorization', `Bearer ${current.token}`);
    sentAt = performance.now();
    return fetch(`${env.apiBaseUrl}${path}`, {
      credentials: 'omit', ...requestInit, headers: outgoing,
      body: json === undefined ? undefined : JSON.stringify(json), signal: controller.signal,
    });
  }
  try {
    let renewed = false;
    if (renewAccessToken && credential?.renewal
      && (performance.now() >= credential.renewAt || Date.now() >= credential.renewAtWallClock)) {
      credential = await renewCredential(credential, credential.renewal);
      if (access !== credential) throw new ApiError('Phiên đăng nhập đã thay đổi.');
      renewed = true;
    }
    let response = await send(credential);
    if (response.status === 401 && credential && access === credential && !keepCredentialOnUnauthorized) {
      if (renewAccessToken && credential.renewal && !renewed) {
        credential = await renewCredential(credential, credential.renewal);
        const method = requestInit.method?.toUpperCase() ?? 'GET';
        if (access === credential && (method === 'GET' || method === 'HEAD')) {
          response = await send(credential);
          if (response.status === 401) discardCredential(credential);
        }
      } else discardCredential(credential);
    }
    if (!response.ok) {
      let errorBody: unknown;
      try {
        errorBody = await response.json();
      } catch {
        // An invalid error body still produces a safe HTTP error.
      }
      const envelope = errorBody && typeof errorBody === 'object' && 'error' in errorBody
        ? errorBody.error : undefined;
      const error = envelope && typeof envelope === 'object' ? envelope as Record<string, unknown> : {};
      const locationDetail = error.code === 'LOCATION_INVALID' && Array.isArray(error.details)
        ? error.details.find((detail) => detail?.field === 'location') : null;
      throw new ApiError(
        `Yêu cầu thất bại (HTTP ${response.status}).`,
        response.status,
        typeof error.code === 'string' ? error.code : undefined,
        typeof error.recovery_action === 'string' ? error.recovery_action : undefined,
        typeof error.retryable === 'boolean' ? error.retryable : undefined,
        typeof locationDetail?.reason === 'string' ? locationDetail.reason : undefined,
        Array.isArray(error.details) ? Number(error.details.find((detail) => detail?.field === 'retry_after_s')?.reason) || undefined : undefined,
      );
    }
    if (response.status === 204) return undefined;
    const result: unknown = await response.json();
    onTiming?.(response.headers, performance.now() - sentAt);
    return result;
  } catch (error) {
    if (error instanceof ApiError || controller.signal.aborted) throw error;
    throw new ApiError('Không nhận được phản hồi hợp lệ từ máy chủ.');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}
