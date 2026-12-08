/**
 * Tipos del contrato con el backend FastAPI.
 *
 * Estos tipos replican los esquemas Pydantic de `backend/app/schemas/`.
 * Si el backend cambia un campo, TypeScript marca el error en compilacion.
 */

/** Rol de un mensaje dentro de una conversacion. */
export type MessageRole = 'user' | 'assistant' | 'system'

/** Categoria turistica de un documento o de una fuente RAG. */
export type TourismCategory =
  | 'destino'
  | 'monumento'
  | 'museo'
  | 'parque_natural'
  | 'gastronomia'
  | 'cultura'
  | 'historia'
  | 'festividad'
  | 'alojamiento'
  | 'actividad'
  | 'recomendacion'
  | 'general'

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

/** Resultado de geocodificacion externa (Nominatim). */
export interface GeoResult {
  label: string
  country_code: string
  lat: number
  lon: number
}

/** Contexto geografico activo de una conversacion. */
export interface Destination {
  country_code: string | null
  country: string | null
  region: string | null
  city: string | null
}

/**
 * Fuente de una respuesta del agente.
 *
 * Union discriminada por `kind`: TypeScript obliga a tratar cada variante
 * y no permite leer un campo que no existe en la variante activa.
 */
export type Source =
  | {
      kind: 'rag'
      document_name: string
      category: TourismCategory
      country: string | null
      region: string | null
      city: string | null
      snippet: string
    }
  | {
      kind: 'tool'
      tool_name: string
      title: string
      detail: string
      url: string | null
    }
  | {
      kind: 'general'
      note: string
    }

/** Alcance geografico de la informacion recuperada. */
export type RetrievalScope = 'city' | 'region' | 'country' | 'global' | 'none'

/** Mensaje dentro de una conversacion. */
export interface Message {
  id: string
  conversation_id: string
  role: MessageRole
  content: string
  sources: Source[]
  tool_trace: string | null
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
  title?: string
  country_code?: string
  country?: string
  region?: string
  city?: string
}

/** Respuesta del agente al enviar un mensaje. */
export interface ChatResponse {
  message: Message
  sources: Source[]
  scope: RetrievalScope
  scope_label: string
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
