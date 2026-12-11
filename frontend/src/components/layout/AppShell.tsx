import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router-dom'
import {
  FileText,
  Globe2,
  LayoutDashboard,
  MapPin,
  MessagesSquare,
  Settings2,
} from 'lucide-react'

import { useAuthStore } from '@/stores/authStore'

const NAVEGACION = [
  { to: '/dashboard', etiqueta: 'Panel', Icono: LayoutDashboard },
  { to: '/destinos', etiqueta: 'Destinos', Icono: MapPin },
  { to: '/chat', etiqueta: 'Conversaciones', Icono: MessagesSquare },
  { to: '/documentos', etiqueta: 'Documentos', Icono: FileText },
] as const

function iniciales(nombre: string): string {
  const partes = nombre.trim().split(/\s+/).filter(Boolean)
  if (partes.length >= 2) {
    return `${partes[0]?.[0] ?? ''}${partes[1]?.[0] ?? ''}`.toUpperCase()
  }
  return nombre.slice(0, 2).toUpperCase()
}

interface AppShellProps {
  title: string
  subtitle?: string
  /** Botones o enlaces alineados a la derecha del título. */
  actions?: ReactNode
  children: ReactNode
}

/**
 * Estructura comun del area privada: barra lateral de navegacion y cabecera.
 *
 * La configuracion de la cuenta no vive en la navegacion principal: se
 * entra desde la tarjeta del perfil, en la parte inferior de la barra.
 * En pantallas pequenas la barra se convierte en una fila de accesos.
 */
export default function AppShell({
  title,
  subtitle,
  actions,
  children,
}: AppShellProps) {
  const user = useAuthStore((estado) => estado.user)
  const nombre = user?.full_name || user?.username || 'Viajero'

  return (
    <div className="min-h-screen overflow-x-hidden bg-sand-50 text-globe-950">
      <div className="mx-auto flex min-h-screen max-w-[1440px]">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-globe-900/10 bg-white/70 px-4 py-6 md:flex">
          <Link to="/dashboard" className="mb-8 flex items-center gap-2.5 px-2">
            <span className="grid size-9 place-items-center rounded-full bg-globe-900 text-white">
              <Globe2 className="size-[18px]" aria-hidden="true" />
            </span>
            <span className="font-display text-lg font-semibold tracking-tight text-globe-950">
              GlobeGuide <span className="text-globe-500">AI</span>
            </span>
          </Link>

          <nav className="space-y-1">
            {NAVEGACION.map(({ to, etiqueta, Icono }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${
                    isActive
                      ? 'bg-globe-100 font-medium text-globe-900'
                      : 'text-globe-600 hover:bg-globe-50 hover:text-globe-900'
                  }`
                }
              >
                <Icono className="size-[18px] shrink-0" aria-hidden="true" />
                {etiqueta}
              </NavLink>
            ))}
          </nav>

          <div className="mt-auto">
            <Link
              to="/perfil"
              className="flex items-center gap-3 rounded-xl border border-globe-900/10 bg-white p-2.5 transition-colors hover:border-globe-400/40 hover:bg-globe-50"
            >
              <span className="grid size-9 shrink-0 place-items-center rounded-full bg-globe-100 text-xs font-semibold text-globe-800">
                {iniciales(nombre)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium text-globe-900">
                  {nombre}
                </span>
                <span className="block truncate text-[11px] text-globe-500">
                  Mi perfil y ajustes
                </span>
              </span>
              <Settings2 className="size-4 shrink-0 text-globe-400" aria-hidden="true" />
            </Link>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex items-center justify-between gap-3 border-b border-globe-900/10 bg-sand-50/90 px-4 py-3 backdrop-blur md:px-8">
            <Link to="/dashboard" className="flex items-center gap-2 md:hidden">
              <span className="grid size-8 place-items-center rounded-full bg-globe-900 text-white">
                <Globe2 className="size-4" aria-hidden="true" />
              </span>
              <span className="font-display text-base font-semibold tracking-tight">
                GlobeGuide <span className="text-globe-500">AI</span>
              </span>
            </Link>

            <p className="hidden text-[11px] font-medium tracking-[0.18em] text-globe-400 uppercase md:block">
              Mi cuenta
            </p>

            <Link
              to="/perfil"
              className="ml-auto flex items-center gap-2 rounded-full border border-globe-900/10 bg-white py-1.5 pr-3 pl-1.5 text-xs font-medium text-globe-800 md:hidden"
            >
              <span className="grid size-7 place-items-center rounded-full bg-globe-100 text-[10px] font-semibold text-globe-800">
                {iniciales(nombre)}
              </span>
              Perfil
            </Link>
          </header>

          <nav className="scrollbar-none flex gap-1 overflow-x-auto border-b border-globe-900/10 px-3 py-2 md:hidden">
            {NAVEGACION.map(({ to, etiqueta, Icono }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs transition-colors ${
                    isActive
                      ? 'bg-globe-900 text-white'
                      : 'text-globe-600 hover:bg-globe-100'
                  }`
                }
              >
                <Icono className="size-3.5" aria-hidden="true" />
                {etiqueta}
              </NavLink>
            ))}
          </nav>

          <main className="flex-1 px-4 py-6 md:px-8 md:py-8">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
              <div>
                <h1 className="font-display text-2xl font-semibold tracking-tight text-globe-950 sm:text-3xl">
                  {title}
                </h1>
                {subtitle && (
                  <p className="mt-1.5 text-sm text-globe-600">{subtitle}</p>
                )}
              </div>
              {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
            </div>

            {children}
          </main>
        </div>
      </div>
    </div>
  )
}
