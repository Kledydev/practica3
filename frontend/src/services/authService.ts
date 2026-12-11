/**
 * Cliente de autenticacion.
 */
import { apiClient, TOKEN_STORAGE_KEY } from './apiClient'
import type { AuthResponse, LoginPayload, RegisterPayload, User } from '@/types/api'

/** Registra un usuario nuevo. */
export async function register(payload: RegisterPayload): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>('/auth/register', payload)
  return data
}

/** Inicia sesion. */
export async function login(payload: LoginPayload): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>('/auth/login', payload)
  return data
}

/** Cierra sesion en el servidor. */
export async function logout(): Promise<void> {
  await apiClient.post('/auth/logout')
}

/** Devuelve el perfil del usuario autenticado. */
export async function fetchProfile(): Promise<User> {
  const { data } = await apiClient.get<User>('/auth/me')
  return data
}

/** Actualiza el nombre visible del usuario autenticado. */
export async function updateProfile(fullName: string | null): Promise<User> {
  const { data } = await apiClient.patch<User>('/auth/me', { full_name: fullName })
  return data
}

/** Cambia la contrasena tras verificar la actual. */
export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  await apiClient.post('/auth/me/password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

/** Guarda el token en el almacenamiento local. */
export function storeToken(token: string): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, token)
}

/** Recupera el token guardado. */
export function readToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

/** Borra el token guardado. */
export function clearToken(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY)
}
