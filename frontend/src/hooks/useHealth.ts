import { useQuery } from '@tanstack/react-query'

import { fetchHealth } from '@/services/healthService'

/**
 * Estado del backend. `refetchInterval` mantiene el panel vivo sin que el
 * usuario tenga que recargar la pagina.
 */
export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: 1,
  })
}
