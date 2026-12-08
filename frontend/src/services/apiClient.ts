/**
 * Cliente HTTP base. Centraliza la URL del backend, el token de acceso
 * y la traduccion de errores a un formato uniforme.
 */
import axios, { AxiosError, type AxiosInstance } from 'axios'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const API_PREFIX = '/api'

/** Error normalizado que composants pueden mostrar sin conocer Axios. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(message: string, status: number, code = 'error') {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }

  /** Indica si el error es un fallo de autenticacion. */
  get isAuthError(): boolean {
    return this.status === 401 || this.status === 403
  }
}

export const TOKEN_STORAGE_KEY = 'globeguide_token'

/** Cliente axios compartido por todos los servicios. */
export const apiClient: AxiosInstance = axios.create({
  baseURL: `${API_URL}${API_PREFIX}`,
  timeout: 120_000, // el agente puede tardar: LLMs + RAG + herramientas
  headers: { 'Content-Type': 'application/json' },
})

// Peticion: anadir el token de acceso si existe.
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Respuesta: traducir errores a ApiError y limpiar la sesion si expira.
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: string; code?: string }>) => {
    if (error.response) {
      const { detail, code } = error.response.data ?? {}
      const message =
        detail ??
        (error.code === 'ECONNABORTED'
          ? 'La solicitud tardo demasiado. Intenta de nuevo.'
          : 'No se pudo completar la solicitud.')

      if (error.response.status === 401) {
        localStorage.removeItem(TOKEN_STORAGE_KEY)
      }
      return Promise.reject(new ApiError(message, error.response.status, code))
    }

    if (error.code === 'ECONNABORTED') {
      return Promise.reject(
        new ApiError('La solicitud tardo demasiado. Intenta de nuevo.', 408, 'timeout'),
      )
    }

    return Promise.reject(
      new ApiError(
        'No hay conexion con el servidor. Revisa que el backend este corriendo.',
        0,
        'network',
      ),
    )
  },
)

export { API_URL }
