export const queueReasons: Record<string, [string, boolean]> = {
  CUSTOMER_REQUEST: ['Khách yêu cầu gặp nhân viên', false],
  ASR_UNCLEAR: ['Chưa nghe rõ khách nói', true],
  ADDRESS_UNRESOLVED: ['Chưa rõ địa chỉ', true],
  TOOL_FAILURE: ['Hệ thống gặp lỗi', true],
  COMPLEX_REQUEST: ['Yêu cầu phức tạp', false],
};

export function normalizeQueueQuery(value: string) {
  return value.trim().replace(/^#\s*/, '').toLowerCase().replaceAll('đ', 'd')
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ');
}
