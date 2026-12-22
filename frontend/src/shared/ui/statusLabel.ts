const labels: Record<string, string> = {
  WAITING: 'Đang chờ hỗ trợ', CLAIMED: 'Đã tiếp nhận', CANCELLED: 'Đã rút yêu cầu',
  RESOLVED: 'Đã kết thúc hỗ trợ', ACTIVE: 'Đang hoạt động', HUMAN_ACTIVE: 'Nhân viên đang hỗ trợ',
  WAITING_HUMAN: 'Đang chờ nhân viên', ENDED: 'Đã kết thúc', PENDING_DISPATCH: 'Đang tìm xe',
  CONFIRMED: 'Đã xác nhận', NO_VEHICLE: 'Không có xe', FAILED: 'Không thành công',
};
export function statusLabel(value: unknown): string {
  return typeof value === 'string' ? labels[value] ?? 'Đang cập nhật' : 'Đang cập nhật';
}
