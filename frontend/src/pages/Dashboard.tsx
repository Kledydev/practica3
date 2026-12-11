import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { formatDistanceToNow } from 'date-fns'
import { es } from 'date-fns/locale'
import {
  ArrowRight,
  BookOpen,
  Database,
  FileText,
  MapPin,
  MessageSquareText,
  MessagesSquare,
  Plus,
} from 'lucide-react'

import AppShell from '@/components/layout/AppShell'
import { useConversations, useCreateConversation } from '@/hooks/useConversations'
import { useDocumentStats } from '@/hooks/useDocuments'
import { useAuthStore } from '@/stores/authStore'
import { useDestinationStore } from '@/stores/destinationStore'

function fechaRelativa(iso: string): string {
  return formatDistanceToNow(new Date(iso), { addSuffix: true, locale: es })
}

/** Resumen del panel: destino, metricas, conversaciones y base documental. */
export default function Dashboard() {
  const navigate = useNavigate()
  const user = useAuthStore((estado) => estado.user)
  const destination = useDestinationStore((estado) => estado.destination)

  const { data: conversaciones, isLoading: cargandoConversaciones } = useConversations()
  const { data: stats, isLoading: cargandoStats } = useDocumentStats()
  const crear = useCreateConversation()
  const [aviso, setAviso] = useState<string | null>(null)
  const setDestination = useDestinationStore((estado) => estado.setDestination)

  // Al entrar desde el login, Zustand no conserva el destino en memoria. Se
  // recupera el de la conversacion mas reciente para que el panel y el chat
  // sigan hablando del mismo lugar.
  useEffect(() => {
    if (destination.country_code || destination.region || destination.city) return
    const ultima = conversaciones?.[0]
    if (!ultima) return
    if (!ultima.country_code && !ultima.region && !ultima.city) return
    setDestination({
      country_code: ultima.country_code,
      country: ultima.country,
      region: ultima.region,
      city: ultima.city,
    })
  }, [conversaciones, destination, setDestination])

  const nombre = user?.full_name || user?.username || 'Viajero'
  const destinoActivo =
    destination.city ?? destination.region ?? destination.country ?? null

  const totalMensajes =
    conversaciones?.reduce(
      (total, conversacion) => total + (conversacion.message_count ?? 0),
      0,
    ) ?? 0
  const recientes = conversaciones?.slice(0, 4) ?? []
  const ultimosDocumentos = stats?.latest.slice(0, 3) ?? []

  async function nuevaConversacion() {
    setAviso(null)
    try {
      const conversacion = await crear.mutateAsync({
        country_code: destination.country_code ?? undefined,
        country: destination.country ?? undefined,
        region: destination.region ?? undefined,
        city: destination.city ?? undefined,
      })
      navigate(`/chat?conversacion=${conversacion.id}`)
    } catch {
      setAviso('No se pudo crear la conversacion. Intenta de nuevo.')
    }
  }

  const acciones = (
    <>
      <Link
        to="/destinos"
        className="inline-flex items-center gap-2 rounded-full border border-globe-900/15 bg-white px-4 py-2.5 text-sm font-medium text-globe-800 transition-colors hover:bg-globe-50"
      >
        <MapPin className="size-4 text-globe-500" aria-hidden="true" />
        Elegir destino
      </Link>
      <button
        onClick={() => void nuevaConversacion()}
        disabled={crear.isPending}
        className="inline-flex items-center gap-2 rounded-full bg-globe-900 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-globe-800 disabled:opacity-50"
      >
        <Plus className="size-4" aria-hidden="true" />
        {crear.isPending ? 'Creando...' : 'Nueva conversacion'}
      </button>
    </>
  )

  return (
    <AppShell
      title={`Hola, ${nombre}`}
      subtitle="Tu destino, tus conversaciones y la base de conocimientos en un vistazo."
      actions={acciones}
    >
      <div className="space-y-6">
        {aviso && (
          <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{aviso}</p>
        )}

        {/* Destino activo */}
        <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-globe-900 via-globe-800 to-globe-700 p-6 text-white shadow-[0_24px_60px_-45px_rgba(19,42,60,0.9)] md:p-8">
          <div className="pointer-events-none absolute -right-16 -top-24 size-64 rounded-full bg-globe-400/20 blur-3xl" />
          <div className="relative flex flex-wrap items-end justify-between gap-6">
            <div>
              <p className="text-[11px] font-medium tracking-[0.18em] text-globe-200/80 uppercase">
                Tu destino actual
              </p>
              <p className="mt-2 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
                {destinoActivo ?? 'Aún no has elegido destino'}
              </p>
              <p className="mt-2 max-w-xl text-sm leading-relaxed text-globe-100/80">
                {destinoActivo
                  ? 'El agente usará este contexto para orientar el clima, los lugares y los documentos que consulte.'
                  : 'Elige país, región y ciudad —o busca cualquier lugar del mundo— para que el guía sepa de dónde hablas.'}
              </p>
            </div>
            <Link
              to={destinoActivo ? '/chat' : '/destinos'}
              className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-2.5 text-sm font-medium text-globe-900 transition-colors hover:bg-globe-50"
            >
              {destinoActivo ? 'Abrir el chat' : 'Elegir mi destino'}
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </div>
        </section>

        {/* Metricas */}
        <section aria-label="Resumen de actividad" className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              etiqueta: 'Conversaciones',
              valor: cargandoConversaciones ? '—' : String(conversaciones?.length ?? 0),
              detalle: 'hilos guardados',
              Icono: MessagesSquare,
            },
            {
              etiqueta: 'Mensajes',
              valor: cargandoConversaciones ? '—' : String(totalMensajes),
              detalle: 'turnos con el guía',
              Icono: MessageSquareText,
            },
            {
              etiqueta: 'Documentos',
              valor: cargandoStats ? '—' : String(stats?.documents ?? 0),
              detalle: 'en la base de conocimientos',
              Icono: FileText,
            },
            {
              etiqueta: 'Fragmentos',
              valor: cargandoStats ? '—' : String(stats?.chunks ?? 0),
              detalle: 'indexados en pgvector',
              Icono: Database,
            },
          ].map(({ etiqueta, valor, detalle, Icono }) => (
            <article
              key={etiqueta}
              className="rounded-2xl border border-globe-900/10 bg-white p-5"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-medium tracking-wide text-globe-500 uppercase">
                  {etiqueta}
                </p>
                <Icono className="size-4 text-globe-300" aria-hidden="true" />
              </div>
              <p className="mt-3 font-display text-3xl font-semibold tracking-tight text-globe-950">
                {valor}
              </p>
              <p className="mt-1 text-xs text-globe-500">{detalle}</p>
            </article>
          ))}
        </section>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          {/* Conversaciones recientes */}
          <section className="min-w-0 rounded-2xl border border-globe-900/10 bg-white p-5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-semibold text-globe-950">
                  Conversaciones recientes
                </h2>
                <p className="mt-0.5 text-xs text-globe-500">
                  Retoma un hilo o empieza uno nuevo.
                </p>
              </div>
              <Link
                to="/chat"
                className="text-xs font-medium text-globe-600 underline-offset-4 hover:text-globe-900 hover:underline"
              >
                Ver todas
              </Link>
            </div>

            <div className="mt-4">
              {cargandoConversaciones ? (
                <p className="py-6 text-sm text-globe-500">Cargando conversaciones...</p>
              ) : recientes.length === 0 ? (
                <div className="rounded-xl border border-dashed border-globe-900/15 bg-globe-50/40 px-4 py-6 text-center">
                  <p className="text-sm font-medium text-globe-800">
                    Aún no tienes conversaciones.
                  </p>
                  <p className="mt-1 text-xs text-globe-500">
                    Pregunta por tu destino y el guía consultará sus fuentes.
                  </p>
                  <button
                    onClick={() => void nuevaConversacion()}
                    disabled={crear.isPending}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-full bg-globe-900 px-4 py-2 text-xs font-medium text-white hover:bg-globe-800 disabled:opacity-50"
                  >
                    <Plus className="size-3.5" aria-hidden="true" />
                    Empezar ahora
                  </button>
                </div>
              ) : (
                <ul className="divide-y divide-globe-900/5">
                  {recientes.map((conversacion) => {
                    const lugar =
                      conversacion.city ??
                      conversacion.region ??
                      conversacion.country ??
                      'Sin destino'
                    return (
                      <li key={conversacion.id}>
                        <Link
                          to={`/chat?conversacion=${conversacion.id}`}
                          className="group flex items-center gap-3 rounded-xl px-2 py-3 transition-colors hover:bg-globe-50/70"
                        >
                          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-globe-50 text-globe-600">
                            <MessagesSquare className="size-4" aria-hidden="true" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium text-globe-900">
                              {conversacion.title}
                            </span>
                            <span className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-globe-500">
                              <span className="inline-flex items-center gap-1">
                                <MapPin className="size-3" aria-hidden="true" />
                                {lugar}
                              </span>
                              <span>· {conversacion.message_count ?? 0} mensajes</span>
                              <span>
                                · {fechaRelativa(conversacion.last_message_at ?? conversacion.updated_at)}
                              </span>
                            </span>
                          </span>
                          <ArrowRight
                            className="size-4 shrink-0 text-globe-300 transition-colors group-hover:text-globe-600"
                            aria-hidden="true"
                          />
                        </Link>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
          </section>

          {/* Base de conocimientos */}
          <section className="min-w-0 rounded-2xl border border-globe-900/10 bg-white p-5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-semibold text-globe-950">
                  Base de conocimientos
                </h2>
                <p className="mt-0.5 text-xs text-globe-500">
                  Lo que el guía puede citar.
                </p>
              </div>
              <BookOpen className="size-4 text-globe-300" aria-hidden="true" />
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-globe-50/70 px-3 py-2.5">
                <p className="font-display text-xl font-semibold text-globe-900">
                  {cargandoStats ? '—' : (stats?.documents ?? 0)}
                </p>
                <p className="text-[11px] text-globe-500">documentos</p>
              </div>
              <div className="rounded-xl bg-sand-100/70 px-3 py-2.5">
                <p className="font-display text-xl font-semibold text-globe-900">
                  {cargandoStats ? '—' : (stats?.chunks ?? 0)}
                </p>
                <p className="text-[11px] text-globe-500">fragmentos</p>
              </div>
            </div>

            <ul className="mt-4 space-y-2">
              {ultimosDocumentos.map((documento) => (
                <li
                  key={documento.id}
                  className="rounded-xl border border-globe-900/5 px-3 py-2.5"
                >
                  <p className="truncate text-sm font-medium text-globe-900">
                    {documento.title}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-globe-500">
                    {[documento.city, documento.region, documento.country]
                      .filter(Boolean)
                      .join(' · ') || 'Sin ubicación'} · {documento.chunk_count}{' '}
                    fragmentos
                  </p>
                </li>
              ))}
              {!cargandoStats && ultimosDocumentos.length === 0 && (
                <li className="rounded-xl border border-dashed border-globe-900/15 px-3 py-4 text-xs text-globe-500">
                  Todavía no hay documentos indexados. Sube una guía para que el
                  agente pueda citarla.
                </li>
              )}
            </ul>

            <Link
              to="/documentos"
              className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-globe-600 hover:text-globe-900"
            >
              <FileText className="size-3.5" aria-hidden="true" />
              Gestionar documentos
              <ArrowRight className="size-3.5" aria-hidden="true" />
            </Link>
          </section>
        </div>
      </div>
    </AppShell>
  )
}
