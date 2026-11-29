import { storefrontApi } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';

export function useDeliveryZones() {
  return useQuery({
    queryKey: storefrontQueryKeys.deliveryZones,
    queryFn: () => storefrontApi.getDeliveryZones(storefrontSlug),
    staleTime: 5 * 60_000,
  });
}

export function useCustomerAddress(enabled = true) {
  return useQuery({
    queryKey: storefrontQueryKeys.customerAddress,
    queryFn: () => storefrontApi.getCustomerAddress(storefrontSlug),
    enabled,
    retry: false,
  });
}
