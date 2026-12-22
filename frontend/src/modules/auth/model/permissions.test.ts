import { describe, expect, it } from 'vitest';
import { canAccessRole, hasPermission } from './permissions';
import { homeForSession, isRole, type AuthSession } from './roles';

const customer: AuthSession = { user: { id: 'c', displayName: 'C' }, roles: ['customer'], source: 'backend' };
const operator: AuthSession = { user: { id: 'o', displayName: 'O' }, roles: ['operator'], source: 'backend' };

describe('UI permission boundary', () => {
  it('does not grant anonymous users queue access', () => {
    expect(hasPermission(null, 'handoff:read-queue')).toBe(false);
    expect(canAccessRole(null, ['operator'])).toBe(false);
  });
  it('keeps customer and operator capabilities separate', () => {
    expect(hasPermission(customer, 'handoff:accept')).toBe(false);
    expect(hasPermission(operator, 'booking:confirm-own')).toBe(false);
    expect(hasPermission(operator, 'call:assist-assigned')).toBe(true);
    expect(canAccessRole(customer, ['operator'])).toBe(false);
  });
  it('rejects unknown role identifiers', () => {
    expect(isRole('admin')).toBe(false);
    expect(isRole(null)).toBe(false);
    expect(homeForSession({ ...customer, roles: [] })).toBe('/forbidden');
  });
});
