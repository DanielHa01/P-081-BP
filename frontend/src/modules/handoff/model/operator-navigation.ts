export const operatorNavigation = {
  queue: { to: '/operator/queue', label: 'Hàng chờ hỗ trợ', icon: 'headset' },
  assigned: { to: '/operator/queue?view=assigned', label: 'Cuộc gọi đang hỗ trợ', icon: 'call' },
  history: { to: '/operator/queue?view=history', label: 'Lịch sử hỗ trợ', icon: 'clock' },
} as const;

export function getOperatorView(search: string) {
  const view = new URLSearchParams(search).get('view');
  return view === 'assigned' || view === 'history' ? view : 'queue';
}
