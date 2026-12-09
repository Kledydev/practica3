import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuthStore } from '@/stores/authStore'
import { ApiError } from '@/services/apiClient'
import { registerSchema } from '@/utils/validators'
import type { RegisterPayload } from '@/types/api'

/**
 * Pagina de registro de usuario nuevo.
 */
export default function Register() {
  const navigate = useNavigate()
  const register = useAuthStore((estado) => estado.register)

  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault()
    setError(null)

    const validado = registerSchema.safeParse({
      email,
      username,
      password,
      full_name: fullName || undefined,
    })
    if (!validado.success) {
      setError(validado.error.issues[0]?.message ?? 'Revisa los datos del formulario.')
      return
    }

    // `full_name` solo se envia si tiene valor: con
    // `exactOptionalPropertyTypes` el backend espera ausente, no `undefined`.
    const { full_name: fullNameEnviado, ...resto } = validado.data
    const payload: RegisterPayload = {
      ...resto,
      ...(fullNameEnviado ? { full_name: fullNameEnviado } : {}),
    }

    setIsSubmitting(true)
    try {
      await register(payload)
      navigate('/dashboard')
    } catch (excepcion) {
      setError(
        excepcion instanceof ApiError
          ? excepcion.message
          : 'No se pudo completar el registro. Intenta de nuevo.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="bg-hero-gradient flex min-h-screen items-center justify-center px-4 py-12">
      <div className="w-full max-w-md">
        <div className="text-center">
          <h1 className="text-globe-900 text-4xl font-bold">
            GlobeGuide <span className="text-globe-500">AI</span>
          </h1>
          <p className="text-globe-700 mt-2">Crea tu cuenta de viajero</p>
        </div>

        <form
          onSubmit={enviar}
          className="bg-white mt-8 space-y-4 rounded-2xl px-6 py-7 shadow-sm"
        >
          <div>
            <label
              htmlFor="full_name"
              className="text-globe-800 mb-1 block text-sm font-medium"
            >
              Nombre completo <span className="text-globe-400">(opcional)</span>
            </label>
            <input
              id="full_name"
              type="text"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Kledy Perez"
              className="focus:ring-globe-500 w-full rounded-xl border border-globe-200 px-4 py-3 focus:ring-2 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="username"
              className="text-globe-800 mb-1 block text-sm font-medium"
            >
              Nombre de usuario
            </label>
            <input
              id="username"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="kledy_viajero"
              className="focus:ring-globe-500 w-full rounded-xl border border-globe-200 px-4 py-3 focus:ring-2 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="email" className="text-globe-800 mb-1 block text-sm font-medium">
              Correo electronico
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="tu@correo.com"
              className="focus:ring-globe-500 w-full rounded-xl border border-globe-200 px-4 py-3 focus:ring-2 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="text-globe-800 mb-1 block text-sm font-medium"
            >
              Contrasena
            </label>
            <input
              id="password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimo 8 caracteres, con letra y numero"
              className="focus:ring-globe-500 w-full rounded-xl border border-globe-200 px-4 py-3 focus:ring-2 focus:outline-none"
            />
          </div>

          {error && (
            <p className="rounded-xl bg-red-100 px-4 py-3 text-sm text-red-800">{error}</p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="bg-globe-600 hover:bg-globe-700 disabled:opacity-50 w-full rounded-xl px-6 py-3 font-medium text-white transition-colors"
          >
            {isSubmitting ? 'Creando cuenta...' : 'Crear cuenta'}
          </button>

          <p className="text-globe-600 text-center text-sm">
            ¿Ya tienes cuenta?{' '}
            <Link to="/login" className="text-globe-700 underline hover:text-globe-900">
              Inicia sesion
            </Link>
          </p>
        </form>
      </div>
    </div>
  )
}
