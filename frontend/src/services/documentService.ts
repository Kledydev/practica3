/**
 * Cliente de la base de conocimientos (documentos).
 */
import { apiClient } from './apiClient'
import type { DocumentDetail, KnowledgeDocument } from '@/types/api'

/**
 * Resumen del estado de la base de conocimientos.
 *
 * Refleja `DocumentStats` del backend: el total de documentos y
 * fragmentos, el reparto por categoria y por pais, y los ultimos
 * documentos indexados.
 */
export interface DocumentStats {
  documents: number
  chunks: number
  by_category: Record<string, number>
  by_country: Record<string, number>
  latest: Array<{
    id: string
    title: string
    city: string | null
    region: string | null
    country: string | null
    category: string
    chunk_count: number
    created_at: string
  }>
}

/**
 * Datos para subir un documento.
 *
 * Los campos opcionales admiten `undefined` de forma explicita: se
 * construyen a partir del destino activo, que puede no tener region o
 * ciudad. `undefined` significa "no informado"; el service omite del
 * FormData los campos que no llegan a definirse.
 */
export interface UploadDocumentPayload {
  file: File
  title?: string | undefined
  country_code?: string | undefined
  country?: string | undefined
  region?: string | undefined
  city?: string | undefined
  category?: string | undefined
  language?: string | undefined
  source?: string | undefined
}

/** Resultado de la subida: el documento y cuantos fragmentos se indexaron. */
export interface UploadDocumentResult {
  document: KnowledgeDocument
  chunks_created: number
}

/** Lista los documentos indexados. */
export async function fetchDocuments(params?: {
  country_code?: string
  category?: string
}): Promise<KnowledgeDocument[]> {
  const { data } = await apiClient.get<KnowledgeDocument[]>('/documents', { params })
  return data
}

/** Detalle de un documento con sus fragmentos vectorizados. */
export async function fetchDocument(id: string): Promise<DocumentDetail> {
  const { data } = await apiClient.get<DocumentDetail>(`/documents/${id}`)
  return data
}

/** Sube un documento y lo indexa en la base de conocimientos. */
export async function uploadDocument(
  payload: UploadDocumentPayload,
): Promise<UploadDocumentResult> {
  const form = new FormData()
  form.append('file', payload.file)

  if (payload.title) form.append('title', payload.title)
  if (payload.country_code) form.append('country_code', payload.country_code)
  if (payload.country) form.append('country', payload.country)
  if (payload.region) form.append('region', payload.region)
  if (payload.city) form.append('city', payload.city)
  if (payload.category) form.append('category', payload.category)
  if (payload.language) form.append('language', payload.language)
  if (payload.source) form.append('source', payload.source)

  // Content-Type lo pone el navegador: el limite del multipart lo define
  // el propio FormData.
  const { data } = await apiClient.post<UploadDocumentResult>('/documents', form, {
    timeout: 180_000,
  })
  return data
}

/** Borra un documento y sus fragmentos vectorizados. */
export async function deleteDocument(id: string): Promise<void> {
  await apiClient.delete(`/documents/${id}`)
}

/** Resumen de la base de conocimientos. */
export async function fetchDocumentStats(): Promise<DocumentStats> {
  const { data } = await apiClient.get<DocumentStats>('/documents/stats')
  return data
}
