import { authApi, type UserSession } from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

export const authQueryKey = ['auth', 'me'] as const;

export function useCurrentUser() {
  return useQuery({
    queryKey: authQueryKey,
    queryFn: authApi.me,
    retry: false,
    staleTime: 5 * 60_000,
  });
}

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: authApi.logout,
    onSuccess: () => {
      queryClient.setQueryData<UserSession | null>(authQueryKey, null);
      queryClient.removeQueries({ queryKey: authQueryKey });
    },
  });
}
