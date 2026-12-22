export const ROLES = ['customer', 'operator'] as const;

export type Role = (typeof ROLES)[number];

export type AuthSession = {
  user: { id: string; displayName: string; avatarUrl?: string };
  roles: Role[];
  source: 'demo' | 'backend';
};

export function isRole(value: unknown): value is Role {
  return value === 'customer' || value === 'operator';
}

export function homeForRole(role: Role): string {
  return role === 'operator' ? '/operator/queue' : '/customer/call';
}

export function homeForSession(session: AuthSession | null): string {
  if (!session) return '/login';
  if (session.roles.includes('customer')) return homeForRole('customer');
  if (session.roles.includes('operator')) return homeForRole('operator');
  return '/forbidden';
}
