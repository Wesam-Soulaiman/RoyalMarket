import type { EmployeeMembership, UserSession } from '@royalmarket/api-client';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface OrganizationState {
  selectedOrganizationId: string | null;
  selectOrganization: (organizationId: string) => void;
  clearOrganization: () => void;
}

export const useOrganizationStore = create<OrganizationState>()(
  persist(
    (set) => ({
      selectedOrganizationId: null,
      selectOrganization: (selectedOrganizationId) => set({ selectedOrganizationId }),
      clearOrganization: () => set({ selectedOrganizationId: null }),
    }),
    {
      name: 'royalmarket-admin-organization',
      partialize: ({ selectedOrganizationId }) => ({ selectedOrganizationId }),
    },
  ),
);

export function resolveMembership(
  user: UserSession,
  selectedOrganizationId: string | null,
): EmployeeMembership | null {
  if (user.employee_memberships.length === 0) return null;

  return (
    user.employee_memberships.find(
      (membership) => membership.organization.id === selectedOrganizationId,
    ) ??
    user.employee_memberships[0] ??
    null
  );
}

export function hasPermission(
  membership: EmployeeMembership | null,
  permissionCode: string,
): boolean {
  return membership?.permission_codes.includes(permissionCode) ?? false;
}
