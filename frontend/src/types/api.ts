/**
 * Tipos del contrato con el backend FastAPI.
 *
 * Estos tipos replican los esquemas Pydantic de `backend/app/schemas/`.
 * Si el backend cambia un campo, TypeScript marca el error en compilacion.
 */

/** Rol de un mensaje dentro de una conversacion. */
export type MessageRole = 'user' | 'assistant' | 'system'

/**
 * Categoria turistica de un documento o de una fuente RAG.
 *
 * Refleja exactamente `DOCUMENT_CATEGORIES` del backend
 * (`backend/app/rag/ingest.py`), que valida y normaliza sin tildes.
 * Si se anade una categoria alli, hay que anadirla aqui: el backend
 * rechaza el resto con `invalid_category`.
 */
export type TourismCategory =
  | 'general'
  | 'cultura'
  | 'historia'
  | 'gastronomia'
  | 'naturaleza'
  | 'aventura'
  | 'playa'
  | 'transporte'
  | 'alojamiento'
  | 'servicios'
  | 'eventos'

/** Lista de categorias, para los selectores de la interfaz. */
export const TOURISM_CATEGORIES: readonly TourismCategory[] = [
  'general',
  'cultura',
  'historia',
  'gastronomia',
  'naturaleza',
  'aventura',
  'playa',
  'transporte',
  'alojamiento',
  'servicios',
  'eventos',
]

/** Usuario autenticado. */
export interface User {
  id: string
  email: string
  username: string
  full_name: string | null
  created_at: string
}

/** Respuesta de autenticacion: usuario + token de acceso. */
export interface AuthResponse {
  user: User
  access_token: string
  token_type: 'bearer'
}

/** Datos para registrarse. */
export interface RegisterPayload {
  email: string
  username: string
  password: string
  full_name?: string
}

/** Datos para iniciar sesion. */
export interface LoginPayload {
  email: string
  password: string
}

/** Pais disponible como destino. */
export interface Country {
  code: string
  name: string
}

/** Region, provincia o estado. */
export interface Region {
  country_code: string
  name: string
}

/** Ciudad con sus coordenadas. */
export interface City {
  country_code: string
  region: string
  name: string
  lat: number | null
  lon: number | null
}

/** Resultado de geocodificacion externa (Nominatim / Open-Meteo). */
export interface GeoResult {
  label: string
  name: string
  country: string
  country_code: string
  region: string | null
  lat: number
  lon: number
  source: 'nominatim' | 'open-meteo'
}

/** Contexto geografico activo de una conversacion. */
export interface Destination {
  country_code: string | null
  country: string | null
  region: string | null
  city: string | null
}

/**
 * Fuente citada en una respuesta del agente.
 *
 * El backend envia una forma comun para los tres tipos (`rag`, `tool` y
 * `general`) y anade campos opcionales segun el origen: los documentos
 * aportan ubicacion, categoria y similitud; las herramientas, su nombre.
 */
export interface MessageSource {
  kind: 'rag' | 'tool' | 'general'
  title: string
  detail: string
  url: string | null
  tool_name?: string
  document_id?: string
  location?: string
  category?: string
  language?: string
  similarity?: number
}

/** Alias historico: una fuente es siempre la misma forma. */
export type Source = MessageSource

/** Llamada a una herramienta registrada en el agente. */
export interface ToolCall {
  name: string
  input: Record<string, unknown>
  output: string
  is_error: boolean
}

/** Alcance geografico de la informacion recuperada. */
export type RetrievalScope = 'city' | 'region' | 'country' | 'global' | 'none'

/** Mensaje dentro de una conversacion. */
export interface Message {
  id: string
  conversation_id: string
  role: MessageRole
  content: string
  sources: MessageSource[]
  tool_trace: Record<string, unknown> | null
  created_at: string
}

/** Conversacion del usuario. */
export interface Conversation {
  id: string
  thread_id: string
  title: string
  country_code: string | null
  country: string | null
  region: string | null
  city: string | null
  created_at: string
  updated_at: string
  last_message_at: string | null
  message_count?: number
}

/** Detalle de una conversacion con su historial. */
export interface ConversationDetail {
  conversation: Conversation
  messages: Message[]
}

/** Datos para crear una conversacion. */
export interface CreateConversationPayload {
  title?: string | undefined
  country_code?: string | undefined
  country?: string | undefined
  region?: string | undefined
  city?: string | undefined
}

/** Respuesta del agente al enviar un mensaje. */
export interface ChatResponse {
  user_message: Message
  message: Message
  sources: MessageSource[]
  tool_calls: ToolCall[]
  scope: RetrievalScope | null
  scope_label: string | null
  thread_id: string
}

/** Documento cargado en la base de conocimientos. */
export interface KnowledgeDocument {
  id: string
  filename: string
  title: string
  country_code: string | null
  country: string | null
  region: string | null
  city: string | null
  category: TourismCategory
  language: string
  source: string
  chunk_count: number
  created_at: string
  status: 'pending' | 'indexed' | 'failed'
}

/** Fragmento almacenado en la base vectorial (solo para verificacion). */
export interface KnowledgeChunk {
  id: string
  content: string
  chunk_index: number
  country: string | null
  region: string | null
  city: string | null
  category: string
  language: string
  doc_name: string
  source: string
  embedding_dimensions: number
}

/** Detalle de un documento con sus fragmentos. */
export interface DocumentDetail {
  document: KnowledgeDocument
  chunks: KnowledgeChunk[]
}

/**
 * Estado de salud del backend.
 *
 * Refleja exactamente la respuesta de `GET /api/health`:
 *   status, database, vector_store, llm, llm_detail, llm_model,
 *   embedding_model, pgvector, version, app
 */
export interface HealthStatus {
  /** "ok" cuando la base de datos y el vector store funcionan. */
  status: 'ok' | 'degraded'
  database: boolean
  vector_store: boolean
  llm: boolean
  /** Detalle del proveedor de IA ("ok", "falta GOOGLE_API_KEY", error...). */
  llm_detail: string
  llm_model: string
  embedding_model: string
  pgvector: boolean
  version: string
  app: string
}
