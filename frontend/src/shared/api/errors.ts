export class ApiUnavailableError extends Error {
  constructor(message = 'Chức năng chưa được kết nối với backend.') {
    super(message);
    this.name = 'ApiUnavailableError';
  }
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
    public readonly code?: string,
    public readonly recoveryAction?: string,
    public readonly retryable?: boolean,
    public readonly locationReason?: string,
    public readonly retryAfterSeconds?: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}
