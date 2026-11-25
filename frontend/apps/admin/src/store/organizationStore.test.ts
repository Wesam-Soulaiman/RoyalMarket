import type { EmployeeMembership, UserSession } from '@royalmarket/api-client';
import { describe, expect, it } from 'vitest';

import { hasPermission, resolveMembership } from '@/store/organizationStore';

const memberships: EmployeeMembership[] = [
  {
    employee_id: 'employee-1',
    employee_code: 'OWNER-001',
    organization: {
      id: 'organization-1',
      slug: 'royal-market',
      name_ar: 'رويال ماركت',
      name_en: 'Royal Market',
    },
    branch_id: null,
    permission_codes: ['catalog.view', 'roles.manage'],
  },
  {
    employee_id: 'employee-2',
    employee_code: 'MANAGER-002',
    organization: {
      id: 'organization-2',
      slug: 'second-market',
      name_ar: 'المتجر الثاني',
      name_en: 'Second Market',
    },
    branch_id: null,
    permission_codes: ['catalog.view'],
  },
];

const user: UserSession = {
  id: 'user-1',
  phone_number: '+963953416602',
  full_name: 'Store Owner',
  preferred_language: 'ar',
  is_phone_verified: true,
  employee_memberships: memberships,
};

describe('organization membership helpers', () => {
  it('selects the requested membership and falls back to the first active membership', () => {
    expect(resolveMembership(user, 'organization-2')?.employee_code).toBe('MANAGER-002');
    expect(resolveMembership(user, 'missing')?.employee_code).toBe('OWNER-001');
  });

  it('checks exact permission codes instead of role names', () => {
    expect(hasPermission(memberships[0] ?? null, 'roles.manage')).toBe(true);
    expect(hasPermission(memberships[1] ?? null, 'roles.manage')).toBe(false);
  });
});
