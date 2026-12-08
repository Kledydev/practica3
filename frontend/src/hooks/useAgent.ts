import { useMutation } from '@tanstack/react-query'

import { sendToAgent } from '@/services/agentService'
import type { AgentPreviewRequest } from '@/types/agent'

/**
 * Envia una pregunta al agente turistico.
 *
 * `useMutation` porque es una accion con efecto (enviar mensaje), no una
 * lectura: no tiene cache ni reintento automatico.
 */
export function useAgent() {
  return useMutation({
    mutationFn: (payload: AgentPreviewRequest) => sendToAgent(payload),
    retry: 0,
  })
}
