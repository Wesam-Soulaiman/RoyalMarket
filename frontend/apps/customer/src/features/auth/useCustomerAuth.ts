import {
  authApi,
  isUnauthorized,
  storefrontApi,
  type StorefrontCustomerAccount,
  type StorefrontCustomerAccountUpdate,
  type UserSession,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { storefrontSlug } from '@/app/config';

export interface CustomerSession {
  user: UserSession;
  account: StorefrontCustomerAccount;
}

export const customerSessionQueryKey = [storefrontSlug, 'customer', 'session'] as const;

export async function createCustomerSession(
  phoneNumber: string,
  password: string,
): Promise<CustomerSession> {
  const user = await authApi.login(phoneNumber, password);
  const account = await storefrontApi.ensureCustomerAccount(storefrontSlug);
  return { user, account };
}

export function useCustomerSession() {
  return useQuery({
    queryKey: customerSessionQueryKey,
    queryFn: async (): Promise<CustomerSession | null> => {
      let user: UserSession;
      try {
        user = await authApi.me();
      } catch (error) {
        if (isUnauthorized(error)) return null;
        throw error;
      }
      const account = await storefrontApi.ensureCustomerAccount(storefrontSlug);
      return { user, account };
    },
    retry: false,
    staleTime: 5 * 60_000,
  });
}

export function useCustomerLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.logout,
    onSuccess: () => {
      queryClient.setQueryData<CustomerSession | null>(customerSessionQueryKey, null);
      queryClient.removeQueries({ queryKey: customerSessionQueryKey });
    },
  });
}

export function useUpdateCustomerAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: StorefrontCustomerAccountUpdate) =>
      storefrontApi.updateCustomerAccount(storefrontSlug, payload),
    onSuccess: (account) => {
      queryClient.setQueryData<CustomerSession | null>(customerSessionQueryKey, (current) =>
        current ? { ...current, account } : current,
      );
    },
  });
}
