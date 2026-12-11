import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  deleteDocument,
  fetchDocumentStats,
  fetchDocuments,
  uploadDocument,
  type UploadDocumentPayload,
} from '@/services/documentService'

/** Lista los documentos de la base de conocimientos. */
export function useDocuments(filters?: { country_code?: string; category?: string }) {
  return useQuery({
    queryKey: ['documents', filters ?? {}],
    queryFn: () => fetchDocuments(filters),
    staleTime: 30_000,
  })
}

/** Resumen de la base de conocimientos. */
export function useDocumentStats() {
  return useQuery({
    queryKey: ['documents', 'stats'],
    queryFn: fetchDocumentStats,
    staleTime: 60_000,
  })
}

/** Sube un documento. `onSuccess` invalida la lista y el resumen. */
export function useUploadDocument() {
  const cliente = useQueryClient()

  return useMutation({
    mutationFn: (payload: UploadDocumentPayload) => uploadDocument(payload),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ['documents'] })
    },
  })
}

/** Borra un documento. */
export function useDeleteDocument() {
  const cliente = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => deleteDocument(id),
    onSuccess: () => {
      void cliente.invalidateQueries({ queryKey: ['documents'] })
    },
  })
}
