import type { AuthSession, Role } from './roles';

export type Permission =
  | 'call:start'
  | 'booking:confirm-own'
  | 'trip:read-own'
  | 'handoff:request'
  | 'handoff:read-queue'
  | 'handoff:accept'
  | 'call:assist-assigned';

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Permission[]>> = {
  customer: ['call:start', 'booking:confirm-own', 'trip:read-own', 'handoff:request'],
  operator: ['handoff:read-queue', 'handoff:accept', 'call:assist-assigned'],
};

/** UI affordance only. The backend must check permission AND resource ownership. */
export function hasPermission(session: AuthSession | null, permission: Permission): boolean {
  return session?.roles.some((role) => ROLE_PERMISSIONS[role].includes(permission)) ?? false;
}

export function canAccessRole(session: AuthSession | null, allowedRoles: readonly Role[]): boolean {
  return session?.roles.some((role) => allowedRoles.includes(role)) ?? false;
}
