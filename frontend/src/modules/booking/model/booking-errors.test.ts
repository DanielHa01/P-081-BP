import { describe, expect, it } from 'vitest';
import { ApiError } from '@/shared/api';
import { classifyBookingError } from './booking-errors';

describe('booking error classification', () => {
  it('uses server codes and status independently of translated messages', () => {
    expect(classifyBookingError(new ApiError('different text', 409, 'NO_VEHICLE'))).toBe('NO_VEHICLE');
    expect(classifyBookingError(new ApiError('Không có xe phù hợp', 503, 'TOOL_UNAVAILABLE'))).toBe('UNAVAILABLE');
    expect(classifyBookingError(new ApiError('', 409, 'QUOTE_EXPIRED'))).toBe('QUOTE_EXPIRED');
    expect(classifyBookingError(new ApiError('', 403))).toBe('REJECTED');
  });
});
