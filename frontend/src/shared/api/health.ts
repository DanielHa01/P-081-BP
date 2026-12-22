import { apiRequest } from './http';
import { ApiError } from './errors';

export interface BackendHealth { status: string; env: string }

/** Existing FastAPI endpoint; validate actual runtime input before trusting its type. */
export async function getBackendHealth(signal?: AbortSignal): Promise<BackendHealth> {
  const result = await apiRequest('/health', { signal });
  if (!result || typeof result !== 'object' || !('status' in result) ||
    typeof result.status !== 'string' || !('env' in result) || typeof result.env !== 'string') {
    throw new ApiError('Health response không đúng hợp đồng API.');
  }
  return { status: result.status, env: result.env };
}
