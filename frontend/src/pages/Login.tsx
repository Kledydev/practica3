import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuthStore } from '@/stores/authStore'
import { ApiError } from '@/services/apiClient'
import { loginSchema } from '@/utils/validators'

/**
 * Pagina de inicio de sesion.
 */
export default function Login() {
  const navigate = useNavigate()
  const login = useAuthStore((estado) => estado.login)

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault()
    setError(null)

    const validado = loginSchema.safeParse({ email, password })
    if (!validado.success) {
      setError(validado.error.issues[0]?.message ?? 'Revisa los datos del formulario.')
      return
    }

    setIsSubmitting(true)
    try {
      await login(validado.data)
      navigate('/dashboard')
    } catch (excepcion) {
      setError(
        excepcion instanceof ApiError
          ? excepcion.message
          : 'No se pudo iniciar sesion. Intenta de nuevo.',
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
          <p className="text-globe-700 mt-2">Inicia sesion para continuar</p>
        </div>

        <form
          onSubmit={enviar}
          className="bg-white mt-8 space-y-4 rounded-2xl px-6 py-7 shadow-sm"
        >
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
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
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
            {isSubmitting ? 'Entrando...' : 'Iniciar sesion'}
          </button>

          <p className="text-globe-600 text-center text-sm">
            ¿No tienes cuenta?{' '}
            <Link to="/register" className="text-globe-700 underline hover:text-globe-900">
              Registrate
            </Link>
          </p>
        </form>
      </div>
    </div>
  )
}
