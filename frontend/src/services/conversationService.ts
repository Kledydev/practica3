/**
 * Cliente de conversaciones y chat persistente.
 *
 * Cada conversacion guarda su `thread_id`: la memoria de LangGraph vive en
 * el backend, ligada a ese hilo. El frontend solo envia el texto; el agente
 * recupera el contexto anterior de Postgres.
 */
import { apiClient } from './apiClient'
import type {
  ChatResponse,
  Conversation,
  ConversationDetail,
  CreateConversationPayload,
} from '@/types/api'

/** Lista las conversaciones del usuario autenticado. */
export async function fetchConversations(): Promise<Conversation[]> {
  const { data } = await apiClient.get<Conversation[]>('/conversations')
  return data
}

/** Crea una conversacion con su contexto geografico. */
export async function createConversation(
  payload: CreateConversationPayload,
): Promise<Conversation> {
  const { data } = await apiClient.post<Conversation>('/conversations', payload)
  return data
}

/** Devuelve una conversacion con todo su historial. */
export async function fetchConversation(id: string): Promise<ConversationDetail> {
  const { data } = await apiClient.get<ConversationDetail>(`/conversations/${id}`)
  return data
}

/** Renombra una conversacion. */
export async function renameConversation(
  id: string,
  title: string,
): Promise<Conversation> {
  const { data } = await apiClient.patch<Conversation>(`/conversations/${id}`, {
    title,
  })
  return data
}

/** Borra una conversacion y su memoria. */
export async function deleteConversation(id: string): Promise<void> {
  await apiClient.delete(`/conversations/${id}`)
}

/**
 * Envia un mensaje y espera la respuesta del agente.
 *
 * El timeout es amplio porque la respuesta puede encadenar LLM + RAG +
 * herramientas externas. `useSendMessage` desactiva los reintentos: repetir
 * una pregunta costosa sin querer seria peor que mostrar el error.
 */
export async function sendMessage(
  conversationId: string,
  content: string,
): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>(
    `/conversations/${conversationId}/messages`,
    { content },
    { timeout: 180_000 },
  )
  return data
}
