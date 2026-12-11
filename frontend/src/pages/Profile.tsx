import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Check,
  KeyRound,
  Lock,
  LogOut,
  Mail,
  ShieldCheck,
  UserRound,
} from 'lucide-react'

import AppShell from '@/components/layout/AppShell'
import { changePassword } from '@/services/authService'
import { useAuthStore } from '@/stores/authStore'
import { passwordSchema } from '@/utils/validators'

function iniciales(nombre: string): string {
  const partes = nombre.trim().split(/\s+/).filter(Boolean)
  if (partes.length >= 2) {
    return `${partes[0]?.[0] ?? ''}${partes[1]?.[0] ?? ''}`.toUpperCase()
  }
  return nombre.slice(0, 2).toUpperCase()
}

/**
 * Perfil del usuario: datos de la cuenta, seguridad y sesion.
 *
 * La configuracion vive aqui, no en la navegacion principal: se llega desde
 * la tarjeta del perfil en la barra lateral del panel.
 */
export default function Profile() {
  const navigate = useNavigate()
  const user = useAuthStore((estado) => estado.user)
  const updateProfile = useAuthStore((estado) => estado.updateProfile)
  const logout = useAuthStore((estado) => estado.logout)

  const [nombre, setNombre] = useState(user?.full_name ?? '')
  const [guardandoNombre, setGuardandoNombre] = useState(false)
  const [avisoNombre, setAvisoNombre] = useState<string | null>(null)
  const [errorNombre, setErrorNombre] = useState<string | null>(null)

  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [confirmar, setConfirmar] = useState('')
  const [guardandoClave, setGuardandoClave] = useState(false)
  const [avisoClave, setAvisoClave] = useState<string | null>(null)
  const [errorClave, setErrorClave] = useState<string | null>(null)

  const nombreVisible = user?.full_name || user?.username || 'Viajero'

  async function guardarNombre(evento: React.FormEvent) {
    evento.preventDefault()
    setAvisoNombre(null)
    setErrorNombre(null)

    const limpio = nombre.trim()
    if (limpio.length > 160) {
      setErrorNombre('El nombre no puede superar los 160 caracteres.')
      return
    }

    setGuardandoNombre(true)
    try {
      await updateProfile(limpio || null)
      setAvisoNombre(
        limpio ? 'Nombre actualizado.' : 'Nombre borrado: se usará tu usuario.',
      )
    } catch (excepcion) {
      setErrorNombre(
        excepcion instanceof Error
          ? excepcion.message
          : 'No se pudo guardar el nombre.',
      )
    } finally {
      setGuardandoNombre(false)
    }
  }

  async function guardarClave(evento: React.FormEvent) {
    evento.preventDefault()
    setAvisoClave(null)
    setErrorClave(null)

    if (nueva !== confirmar) {
      setErrorClave('La nueva contraseña y su confirmación no coinciden.')
      return
    }

    const validada = passwordSchema.safeParse(nueva)
    if (!validada.success) {
      setErrorClave(
        validada.error.issues[0]?.message ?? 'Revisa la nueva contraseña.',
      )
      return
    }

    setGuardandoClave(true)
    try {
      await changePassword(actual, validada.data)
      setActual('')
      setNueva('')
      setConfirmar('')
      setAvisoClave('Contraseña actualizada. Úsala en tu próximo inicio de sesión.')
    } catch (excepcion) {
      setErrorClave(
        excepcion instanceof Error
          ? excepcion.message
          : 'No se pudo cambiar la contraseña.',
      )
    } finally {
      setGuardandoClave(false)
    }
  }

  async function cerrarSesion() {
    await logout()
    navigate('/login')
  }

  return (
    <AppShell
      title="Mi perfil"
      subtitle="Tus datos, la seguridad de la cuenta y la sesión actual."
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        {/* Datos de la cuenta */}
        <section className="rounded-2xl border border-globe-900/10 bg-white p-6">
          <div className="flex items-center gap-4">
            <span className="grid size-14 place-items-center rounded-full bg-globe-100 font-display text-lg font-semibold text-globe-800">
              {iniciales(nombreVisible)}
            </span>
            <div className="min-w-0">
              <h2 className="font-display text-lg font-semibold text-globe-950">
                {nombreVisible}
              </h2>
              <p className="truncate text-sm text-globe-500">{user?.email}</p>
            </div>
          </div>

          <dl className="mt-6 space-y-3 border-t border-globe-900/10 pt-5 text-sm">
            <div className="flex items-center justify-between gap-4">
              <dt className="flex items-center gap-2 text-globe-500">
                <UserRound className="size-4" aria-hidden="true" />
                Usuario
              </dt>
              <dd className="font-medium text-globe-900">{user?.username}</dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="flex items-center gap-2 text-globe-500">
                <Mail className="size-4" aria-hidden="true" />
                Correo
              </dt>
              <dd className="truncate font-medium text-globe-900">{user?.email}</dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-globe-500">Miembro desde</dt>
              <dd className="font-medium text-globe-900">
                {user ? new Date(user.created_at).toLocaleDateString('es-ES') : '—'}
              </dd>
            </div>
          </dl>

          <form onSubmit={(evento) => void guardarNombre(evento)} className="mt-6 border-t border-globe-900/10 pt-5">
            <label
              htmlFor="nombre"
              className="text-xs font-medium tracking-wide text-globe-600 uppercase"
            >
              Nombre visible
            </label>
            <div className="mt-2 flex flex-col gap-2 sm:flex-row">
              <input
                id="nombre"
                value={nombre}
                onChange={(evento) => setNombre(evento.target.value)}
                maxLength={160}
                placeholder="Cómo quieres que te llame el guía"
                className="w-full flex-1 rounded-xl border border-globe-900/15 bg-sand-50 px-4 py-2.5 text-sm text-globe-900 focus:ring-2 focus:ring-globe-400/50 focus:outline-none"
              />
              <button
                type="submit"
                disabled={guardandoNombre}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-globe-900 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-globe-800 disabled:opacity-50"
              >
                <Check className="size-4" aria-hidden="true" />
                {guardandoNombre ? 'Guardando...' : 'Guardar'}
              </button>
            </div>
            <p className="mt-2 text-xs text-globe-500">
              El correo y el nombre de usuario no se cambian desde aquí.
            </p>

            {avisoNombre && (
              <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                {avisoNombre}
              </p>
            )}
            {errorNombre && (
              <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                {errorNombre}
              </p>
            )}
          </form>

          <div className="mt-6 rounded-xl bg-globe-50/70 p-4">
            <p className="flex items-center gap-2 text-xs font-semibold text-globe-800">
              <Lock className="size-3.5" aria-hidden="true" />
              Privacidad
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-globe-600">
              Solo tú puedes ver tus conversaciones. La memoria del agente se
              guarda por hilo en la base de datos y se elimina cuando borras la
              conversación.
            </p>
          </div>
        </section>

        <div className="space-y-4">
          {/* Seguridad */}
          <section className="rounded-2xl border border-globe-900/10 bg-white p-6">
            <div className="flex items-center gap-2">
              <ShieldCheck className="size-5 text-globe-600" aria-hidden="true" />
              <h2 className="font-display text-lg font-semibold text-globe-950">
                Seguridad
              </h2>
            </div>
            <p className="mt-1 text-sm text-globe-600">
              Cambia la contraseña con la que entras a tu cuenta.
            </p>

            <form onSubmit={(evento) => void guardarClave(evento)} className="mt-5 space-y-3">
              <div>
                <label htmlFor="actual" className="text-xs font-medium text-globe-600">
                  Contraseña actual
                </label>
                <input
                  id="actual"
                  type="password"
                  autoComplete="current-password"
                  value={actual}
                  onChange={(evento) => setActual(evento.target.value)}
                  required
                  className="mt-1 w-full rounded-xl border border-globe-900/15 bg-sand-50 px-4 py-2.5 text-sm text-globe-900 focus:ring-2 focus:ring-globe-400/50 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="nueva" className="text-xs font-medium text-globe-600">
                  Nueva contraseña
                </label>
                <input
                  id="nueva"
                  type="password"
                  autoComplete="new-password"
                  value={nueva}
                  onChange={(evento) => setNueva(evento.target.value)}
                  required
                  className="mt-1 w-full rounded-xl border border-globe-900/15 bg-sand-50 px-4 py-2.5 text-sm text-globe-900 focus:ring-2 focus:ring-globe-400/50 focus:outline-none"
                />
                <p className="mt-1 text-[11px] text-globe-500">
                  Mínimo 8 caracteres, con al menos una letra y un número.
                </p>
              </div>
              <div>
                <label htmlFor="confirmar" className="text-xs font-medium text-globe-600">
                  Repite la nueva contraseña
                </label>
                <input
                  id="confirmar"
                  type="password"
                  autoComplete="new-password"
                  value={confirmar}
                  onChange={(evento) => setConfirmar(evento.target.value)}
                  required
                  className="mt-1 w-full rounded-xl border border-globe-900/15 bg-sand-50 px-4 py-2.5 text-sm text-globe-900 focus:ring-2 focus:ring-globe-400/50 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={guardandoClave}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-globe-900 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-globe-800 disabled:opacity-50"
              >
                <KeyRound className="size-4" aria-hidden="true" />
                {guardandoClave ? 'Actualizando...' : 'Cambiar contraseña'}
              </button>

              {avisoClave && (
                <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                  {avisoClave}
                </p>
              )}
              {errorClave && (
                <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                  {errorClave}
                </p>
              )}
            </form>
          </section>

          {/* Sesion */}
          <section className="rounded-2xl border border-globe-900/10 bg-white p-6">
            <h2 className="font-display text-lg font-semibold text-globe-950">
              Sesión
            </h2>
            <p className="mt-1 text-sm text-globe-600">
              El acceso se guarda en este navegador. Ciérralo si usas un equipo
              compartido.
            </p>
            <button
              onClick={() => void cerrarSesion()}
              className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl border border-globe-900/15 px-4 py-2.5 text-sm font-medium text-globe-800 transition-colors hover:bg-globe-50"
            >
              <LogOut className="size-4" aria-hidden="true" />
              Cerrar sesión
            </button>
          </section>
        </div>
      </div>
    </AppShell>
  )
}
