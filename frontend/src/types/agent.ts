import { z } from 'zod'

/**
 * Esquemas de validacion para las peticiones al agente.
 *
 * Reflejan los modelos Pydantic de `backend/app/api/routes/agent_preview.py`.
 */

/** Contexto geografico de una consulta. */
export const destinationSchema = z.object({
  country_code: z.string().max(2).nullable().optional(),
  country: z.string().max(120).nullable().optional(),
  region: z.string().max(160).nullable().optional(),
  city: z.string().max(160).nullable().optional(),
})

export type DestinationInput = z.infer<typeof destinationSchema>

/** Peticion de prueba del agente. */
export const agentPreviewRequestSchema = z.object({
  message: z.string().min(1, 'Escribe una pregunta.').max(2000),
  country_code: z.string().max(2).nullable().optional(),
  country: z.string().max(120).nullable().optional(),
  region: z.string().max(160).nullable().optional(),
  city: z.string().max(160).nullable().optional(),
})

export type AgentPreviewRequest = z.infer<typeof agentPreviewRequestSchema>

/** Llamada a una herramienta registrada en el agente. */
export const toolCallSchema = z.object({
  name: z.string(),
  input: z.record(z.string(), z.unknown()),
  output: z.string(),
  is_error: z.boolean(),
})

export type ToolCall = z.infer<typeof toolCallSchema>

/** Fuente mostrada junto a la respuesta del agente. */
export const agentSourceSchema = z.object({
  kind: z.enum(['rag', 'tool', 'general']),
  tool_name: z.string().optional(),
  title: z.string(),
  detail: z.string(),
  url: z.string().nullable().optional(),
})

export type AgentSource = z.infer<typeof agentSourceSchema>

/** Respuesta del endpoint de vista previa del agente. */
export const agentPreviewResponseSchema = z.object({
  content: z.string(),
  tool_calls: z.array(toolCallSchema),
  sources: z.array(agentSourceSchema),
  destination: z.string(),
  used_tools: z.boolean(),
})

export type AgentPreviewResponse = z.infer<typeof agentPreviewResponseSchema>
