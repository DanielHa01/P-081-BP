/** Thời gian chờ tính từ created_at do server trả, dạng mm:ss (hoặc "Xh Yp" khi quá một giờ). */
export function waitLabel(createdAt: unknown, now: number) {
  if (typeof createdAt !== 'string') return '';
  const start = Date.parse(createdAt);
  if (Number.isNaN(start)) return '';
  const seconds = Math.max(0, Math.floor((now - start) / 1000));
  if (seconds >= 3600) return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}p`;
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
}
