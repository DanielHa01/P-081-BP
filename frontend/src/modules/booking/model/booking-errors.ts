import { ApiError } from '@/shared/api';

export type BookingErrorKind = 'NO_VEHICLE' | 'QUOTE_EXPIRED' | 'REJECTED' | 'UNAVAILABLE';
export function classifyBookingError(error: unknown): BookingErrorKind {
  if (error instanceof ApiError && error.code === 'NO_VEHICLE') return 'NO_VEHICLE';
  if (error instanceof ApiError && error.code === 'QUOTE_EXPIRED') return 'QUOTE_EXPIRED';
  if (error instanceof ApiError && error.status && error.status >= 400 && error.status < 500) return 'REJECTED';
  return 'UNAVAILABLE';
}

export function addressFailureMessage(error: unknown, subject: string): string | undefined {
  if (!(error instanceof ApiError)) return;
  if (error.code === 'OUTSIDE_VIETNAM') return `${subject} nằm ngoài Việt Nam. Vui lòng chọn địa chỉ khác.`;
  if (error.code === 'OUTSIDE_SERVICE_AREA' || error.locationReason === 'OUTSIDE_SERVICE_AREA') {
    return `${subject} nằm ngoài vùng phục vụ hiện tại. Vui lòng chọn địa chỉ khác.`;
  }
  if (error.code === 'LOCATION_UNVERIFIED') return 'Chưa xác minh được vị trí. Hãy chọn một địa chỉ cụ thể hơn.';
  if (error.code === 'ADDRESS_NUMBER_UNVERIFIED') return 'Chưa xác minh được số nhà. Hãy thêm khu vực hoặc chọn một ghim phù hợp khi tìm theo tên đường.';
  if (error.code === 'STALE_CONTEXT') return 'Hành trình vừa thay đổi. Hãy chọn lại địa chỉ.';
  if (error.code === 'CANDIDATE_INVALID') return 'Gợi ý địa chỉ đã hết hạn hoặc thay đổi. Hãy tìm lại rồi chọn kết quả.';
  if (error.code?.startsWith('PROVIDER_') || error.code === 'TOOL_UNAVAILABLE') {
    return 'Dịch vụ tra địa chỉ đang gián đoạn. Hãy thử lại.';
  }
}
