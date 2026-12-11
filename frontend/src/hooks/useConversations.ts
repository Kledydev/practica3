import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  createConversation,
  deleteConversation,
  fetchConversation,
  fetchConversations,
  renameConversation,
  sendMessage,
} from '@/services/conversationService'
import type { CreateConversationPayload } from '@/types/api'

/** Conversaciones del usuario, de la mas reciente a la mas antigua. */
export function useConversations() {
  return useQuery({
    queryKey: ['conversations'],
    queryFn: fetchConversations,
    staleTime: 15_000,
  })
}

/** Historial completo de una conversacion. */
export function useConversation(id: string | null) {
  return useQuery({
    queryKey: ['conversations', id],
    queryFn: () => fetchConversation(id as string),
    enabled: Boolean(id),
    staleTime: 5_000,
  })
}

/** Crea una conversacion. */
export function useCreateConversation() {
  const cliente = useQueryClient()
  return useMutation({
    mutationFn: (payload: CreateConversationPayload) => createConversation(payload),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ['conversations'] })
    },
  })
}

/** Renombra una conversacion. */
export function useRenameConversation() {
  const cliente = useQueryClient()
  return useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) =>
      renameConversation(id, title),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ['conversations'] })
    },
  })
}

/** Borra una conversacion y su memoria persistente. */
export function useDeleteConversation() {
  const cliente = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteConversation(id),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ['conversations'] })
    },
  })
}

/** Envia un mensaje al agente dentro de una conversacion. */
export function useSendMessage() {
  const cliente = useQueryClient()
  return useMutation({
    mutationFn: ({
      conversationId,
      content,
    }: {
      conversationId: string
      content: string
    }) => sendMessage(conversationId, content),
    retry: 0,
    onSuccess: (_datos, variables) => {
      void cliente.invalidateQueries({
        queryKey: ['conversations', variables.conversationId],
      })
      void cliente.invalidateQueries({ queryKey: ['conversations'] })
    },
  })
}
