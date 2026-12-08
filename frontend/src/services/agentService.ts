/**
 * Cliente del agente turistico.
 *
 * `POST /api/agent-preview` solo existe en desarrollo: el backend lo
 * desactiva con `ENABLE_AGENT_PREVIEW=false` y responde 404. El chat real
 * (`/api/conversations/{id}/messages`) llega con la FASE 8.
 */
import { apiClient } from './apiClient'
import type { AgentPreviewRequest, AgentPreviewResponse } from '@/types/agent'

/**
 * Envia una pregunta al agente turistico.
 *
 * @throws {ApiError} 404 si la vista previa esta desactivada en el backend.
 */
export async function sendToAgent(
  payload: AgentPreviewRequest,
): Promise<AgentPreviewResponse> {
  const { data } = await apiClient.post<AgentPreviewResponse>('/agent-preview', payload)
  return data
}
