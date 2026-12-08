/**
 * Cliente de los endpoints de salud del backend.
 */
import { apiClient } from './apiClient'
import type { HealthStatus } from '@/types/api'

/**
 * Consulta el estado del backend.
 *
 * `GET /api/health` comprueba en el servidor la conexion a la base de
 * datos, la extension pgvector y el proveedor de IA.
 */
export async function fetchHealth(): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>('/health')
  return data
}

/**
 * Sonde rapido para saber si el backend esta vivo.
 * No lanza error si falla: devuelve `false` para que la UI pueda mostrar
 * un aviso de "servidor no disponible" en lugar de romperse.
 */
export async function pingBackend(): Promise<boolean> {
  try {
    const response = await apiClient.get<HealthStatus>('/health', { timeout: 15_000 })
    return response.data.status !== 'degraded'
  } catch {
    return false
  }
}
