import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Compass,
  Database,
  Globe2,
  MapPin,
  ShieldCheck,
  Terminal,
  Wrench,
} from 'lucide-react'

import { useAuthStore } from '@/stores/authStore'
import {
  renderAsciiGlobe,
  rotationDegrees,
} from '@/utils/asciiGlobe'

const CAPACIDADES = [
  {
    codigo: '01',
    icono: BookOpen,
    titulo: 'RAG documental',
    texto:
      'Convierte tus PDF, TXT y Markdown en fragmentos citables. El agente recupera el pasaje exacto antes de responder.',
    comando: 'pgvector · HNSW · gemini-embedding-2',
  },
  {
    codigo: '02',
    icono: Database,
    titulo: 'Memoria persistente',
    texto:
      'Cada conversación conserva su hilo en Postgres. El contexto sobrevive a una recarga y a un reinicio del backend.',
    comando: 'PostgresSaver · thread_id · checkpoint',
  },
  {
    codigo: '03',
    icono: Wrench,
    titulo: 'Herramientas vivas',
    texto:
      'Clima, lugares con artículo enciclopédico y coordenadas reales. Sin datos inventados: cada fuente se declara.',
    comando: 'Open-Meteo · Wikipedia · OpenStreetMap',
  },
  {
    codigo: '04',
    icono: ShieldCheck,
    titulo: 'Aislamiento real',
    texto:
      'JWT, contraseñas con bcrypt y consultas filtradas por usuario. Conocer un identificador no da acceso a nada.',
    comando: 'JWT · bcrypt · user_id',
  },
] as const

const PASOS = [
  {
    numero: '01',
    titulo: 'Elige el destino',
    texto: 'País → región → ciudad desde el catálogo, o busca cualquier lugar del mundo.',
  },
  {
    numero: '02',
    titulo: 'Pregunta sin formato',
    texto: '“¿Qué puedo hacer tres días en Portoviejo?”. El idioma lo eliges tú.',
  },
  {
    numero: '03',
    titulo: 'El agente decide',
    texto: 'Combina documentos, clima, lugares y geocodificación según lo que necesite.',
  },
  {
    numero: '04',
    titulo: 'Lee con fuentes',
    texto: 'Cada respuesta despliega el documento, la herramienta o la recomendación usada.',
  },
] as const

function AsciiEarth() {
  const [rotacion, setRotacion] = useState(0.6)
  const arrastrando = useRef(false)
  const ultimoX = useRef(0)

  const fotograma = useMemo(() => renderAsciiGlobe(rotacion), [rotacion])
  const longitud = rotationDegrees(rotacion).toFixed(1)

  useEffect(() => {
    const movimientoReducido = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches
    if (movimientoReducido) return

    let raf = 0
    let ultimo = 0
    const animar = (tiempo: number) => {
      if (!arrastrando.current && tiempo - ultimo > 70) {
        ultimo = tiempo
        setRotacion((actual) => actual + 0.04)
      }
      raf = requestAnimationFrame(animar)
    }
    raf = requestAnimationFrame(animar)
    return () => cancelAnimationFrame(raf)
  }, [])

  function alPulsar(evento: React.PointerEvent<HTMLDivElement>) {
    arrastrando.current = true
    ultimoX.current = evento.clientX
    evento.currentTarget.setPointerCapture(evento.pointerId)
  }

  function alMover(evento: React.PointerEvent<HTMLDivElement>) {
    if (!arrastrando.current) return
    const delta = evento.clientX - ultimoX.current
    ultimoX.current = evento.clientX
    setRotacion((actual) => actual - delta * 0.012)
  }

  function alSoltar(evento: React.PointerEvent<HTMLDivElement>) {
    arrastrando.current = false
    try {
      evento.currentTarget.releasePointerCapture(evento.pointerId)
    } catch {
      // El puntero ya se habia liberado (por ejemplo, al salir de la ventana).
    }
  }

  return (
    <div className="relative overflow-hidden rounded-2xl border border-emerald-300/20 bg-[#05161f]/85 shadow-[0_0_90px_-24px_rgba(16,185,129,0.55)] backdrop-blur">
      <div className="flex items-center justify-between border-b border-emerald-300/15 px-4 py-2.5 font-mono text-[10px] tracking-[0.22em] text-emerald-200/60 uppercase">
        <span className="flex items-center gap-2">
          <span className="landing-live size-1.5 rounded-full bg-emerald-400" />
          ascii-earth // live
        </span>
        <span>lon {longitud}°</span>
      </div>

      <div
        className="relative flex cursor-grab justify-center overflow-hidden px-2 py-3 active:cursor-grabbing"
        style={{ touchAction: 'none' }}
        onPointerDown={alPulsar}
        onPointerMove={alMover}
        onPointerUp={alSoltar}
        onPointerCancel={alSoltar}
      >
        <div className="landing-scan pointer-events-none" />
        <div className="relative select-none">
          <pre aria-hidden="true" className="ascii-globe ascii-globe--stars">
            {fotograma.stars}
          </pre>
          <pre
            aria-hidden="true"
            className="ascii-globe ascii-globe--ocean absolute inset-0"
          >
            {fotograma.ocean}
          </pre>
          <pre
            aria-hidden="true"
            className="ascii-globe ascii-globe--land absolute inset-0"
          >
            {fotograma.land}
          </pre>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-emerald-300/15 px-4 py-2.5 font-mono text-[10px] tracking-[0.14em] text-emerald-200/45 uppercase">
        <span className="flex items-center gap-1.5">
          <Compass className="size-3" />
          arrastra para girar
        </span>
        <span>Natural Earth 1:110m</span>
      </div>
    </div>
  )
}

export default function Landing() {
  const autenticado = useAuthStore((estado) => estado.isAuthenticated)
  const entrar = autenticado ? '/dashboard' : '/register'

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#04121a] text-globe-100">
      <div className="landing-grid pointer-events-none absolute inset-0" />
      <div className="pointer-events-none absolute -top-40 left-1/2 h-[34rem] w-[34rem] -translate-x-1/2 rounded-full bg-emerald-400/10 blur-[130px]" />
      <div className="pointer-events-none absolute right-[-12rem] top-1/3 h-[26rem] w-[26rem] rounded-full bg-cyan-400/10 blur-[120px]" />

      <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5 md:px-8">
        <Link
          to="/"
          className="flex items-center gap-2 font-mono text-sm font-semibold tracking-[0.18em] text-emerald-100"
        >
          <Globe2 className="size-5 text-emerald-300" />
          GLOBEGUIDE<span className="text-emerald-400">_AI</span>
        </Link>

        <nav className="flex items-center gap-2 text-sm md:gap-5">
          <a
            href="#sistema"
            className="hidden text-globe-200/70 transition-colors hover:text-emerald-200 md:inline"
          >
            Sistema
          </a>
          <a
            href="#flujo"
            className="hidden text-globe-200/70 transition-colors hover:text-emerald-200 md:inline"
          >
            Flujo
          </a>
          <Link
            to="/health"
            className="hidden font-mono text-xs tracking-wider text-globe-200/60 transition-colors hover:text-emerald-200 sm:inline"
          >
            /health
          </Link>
          {autenticado ? (
            <Link
              to="/dashboard"
              className="rounded-full border border-emerald-300/30 bg-emerald-300/10 px-4 py-2 font-mono text-xs tracking-wider text-emerald-100 transition-colors hover:bg-emerald-300/20"
            >
              Ir al panel
            </Link>
          ) : (
            <>
              <Link
                to="/login"
                className="rounded-full px-3 py-2 text-globe-100/80 transition-colors hover:text-white"
              >
                Iniciar sesión
              </Link>
              <Link
                to="/register"
                className="rounded-full border border-emerald-300/30 bg-emerald-300/10 px-4 py-2 font-mono text-xs tracking-wider text-emerald-100 transition-colors hover:bg-emerald-300/20"
              >
                Crear cuenta
              </Link>
            </>
          )}
        </nav>
      </header>

      <main className="relative z-10 mx-auto grid max-w-7xl items-center gap-12 px-5 pb-16 pt-8 md:px-8 lg:grid-cols-[0.92fr_1.08fr] lg:gap-10 lg:pb-24 lg:pt-14">
        <section>
          <p className="inline-flex items-center gap-2 rounded-full border border-emerald-300/20 bg-emerald-300/5 px-3 py-1.5 font-mono text-[10px] tracking-[0.22em] text-emerald-200/80 uppercase">
            <span className="landing-live size-1.5 rounded-full bg-emerald-400" />
            guía turístico digital · 12 fases
          </p>

          <h1 className="mt-6 text-5xl leading-[0.95] font-semibold tracking-tight text-white sm:text-6xl xl:text-7xl">
            El mundo,
            <br />
            <span className="bg-gradient-to-r from-emerald-200 via-teal-300 to-cyan-300 bg-clip-text text-transparent">
              en ASCII.
            </span>
          </h1>

          <p className="mt-6 max-w-xl text-base leading-relaxed text-globe-200/75 md:text-lg">
            GlobeGuide AI convierte un destino en una conversación con memoria.
            Documentos propios, clima, lugares y coordenadas reales, siempre con
            la fuente a la vista.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to={entrar}
              className="group inline-flex items-center gap-2 rounded-full bg-emerald-400 px-6 py-3 text-sm font-semibold text-[#04121a] transition-colors hover:bg-emerald-300"
            >
              {autenticado ? 'Abrir mi panel' : 'Explorar el mundo'}
              <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
            <a
              href="#sistema"
              className="inline-flex items-center gap-2 rounded-full border border-globe-200/20 px-6 py-3 text-sm text-globe-100/85 transition-colors hover:border-emerald-300/40 hover:text-white"
            >
              <Terminal className="size-4 text-emerald-300" />
              Ver el sistema
            </a>
          </div>

          <p className="mt-4 font-mono text-[10px] tracking-[0.18em] text-globe-300/45 uppercase">
            sin datos simulados · Neon · Gemini · Open-Meteo · Wikipedia
          </p>

          <dl className="mt-10 grid max-w-xl grid-cols-2 gap-x-6 gap-y-5 border-t border-globe-200/10 pt-6 sm:grid-cols-4">
            {[
              ['12', 'fases'],
              ['84', 'pruebas'],
              ['4', 'herramientas'],
              ['100%', 'servicios reales'],
            ].map(([valor, etiqueta]) => (
              <div key={etiqueta}>
                <dt className="font-mono text-2xl text-emerald-200">{valor}</dt>
                <dd className="mt-1 font-mono text-[10px] tracking-[0.16em] text-globe-300/50 uppercase">
                  {etiqueta}
                </dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-label="Globo terráqueo en arte ASCII">
          <AsciiEarth />
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] tracking-[0.14em] text-emerald-200/40 uppercase">
            <span>$ globe --render --live</span>
            <span>100 columnas · 48 filas · 4.800 celdas</span>
          </div>
        </section>
      </main>

      <section
        id="sistema"
        className="relative z-10 bg-sand-50 px-5 py-20 text-globe-950 md:px-8 lg:py-28"
      >
        <div className="mx-auto max-w-7xl">
          <div className="grid gap-6 lg:grid-cols-[0.85fr_1.15fr] lg:items-end">
            <div>
              <p className="font-mono text-[11px] tracking-[0.28em] text-globe-500 uppercase">
                // qué hay dentro
              </p>
              <h2 className="mt-3 text-4xl font-semibold tracking-tight text-globe-950 md:text-5xl">
                Un guía con memoria,
                <br />
                no un buscador.
              </h2>
            </div>
            <p className="max-w-2xl text-base leading-relaxed text-globe-700 lg:justify-self-end">
              Cuatro piezas trabajan juntas: recuperación documental, herramientas
              externas, memoria de conversación y aislamiento por usuario. El
              agente decide cuál usar y lo declara en cada respuesta.
            </p>
          </div>

          <div className="mt-12 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {CAPACIDADES.map((capacidad) => {
              const Icono = capacidad.icono
              return (
                <article
                  key={capacidad.codigo}
                  className="group flex flex-col rounded-2xl border border-globe-900/10 bg-white p-5 shadow-sm transition-all hover:-translate-y-1 hover:border-globe-400/40 hover:shadow-md"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] tracking-[0.2em] text-globe-400">
                      [{capacidad.codigo}]
                    </span>
                    <Icono className="size-5 text-globe-500 transition-colors group-hover:text-globe-700" />
                  </div>
                  <h3 className="mt-5 text-lg font-semibold text-globe-900">
                    {capacidad.titulo}
                  </h3>
                  <p className="mt-2 flex-1 text-sm leading-relaxed text-globe-600">
                    {capacidad.texto}
                  </p>
                  <code className="mt-5 block border-t border-globe-900/10 pt-3 font-mono text-[10px] leading-relaxed text-globe-400">
                    {capacidad.comando}
                  </code>
                </article>
              )
            })}
          </div>
        </div>
      </section>

      <section
        id="flujo"
        className="relative overflow-hidden bg-[#071a24] px-5 py-20 md:px-8 lg:py-28"
      >
        <div className="landing-grid pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative mx-auto grid max-w-7xl gap-12 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
          <div>
            <p className="font-mono text-[11px] tracking-[0.28em] text-emerald-300/60 uppercase">
              // del mapa a la respuesta
            </p>
            <h2 className="mt-3 text-4xl font-semibold tracking-tight text-white md:text-5xl">
              Cuatro pasos.
              <br />
              Cero cajas negras.
            </h2>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-globe-200/65">
              El agente no adivina: elige entre documentos y servicios en vivo, y
              devuelve el rastro de lo que usó. Si no encuentra un dato, lo dice.
            </p>

            <ol className="mt-9 space-y-5">
              {PASOS.map((paso) => (
                <li key={paso.numero} className="flex gap-4">
                  <span className="mt-0.5 font-mono text-xs text-emerald-300/70">
                    {paso.numero}
                  </span>
                  <div>
                    <h3 className="text-base font-medium text-globe-50">
                      {paso.titulo}
                    </h3>
                    <p className="mt-1 text-sm leading-relaxed text-globe-200/55">
                      {paso.texto}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </div>

          <div className="overflow-hidden rounded-2xl border border-emerald-300/20 bg-[#031018]/90 shadow-[0_0_80px_-30px_rgba(16,185,129,0.5)]">
            <div className="flex items-center justify-between border-b border-emerald-300/15 px-4 py-2.5 font-mono text-[10px] tracking-[0.18em] text-emerald-200/50 uppercase">
              <span className="flex items-center gap-1.5">
                <span className="size-1.5 rounded-full bg-red-400/70" />
                <span className="size-1.5 rounded-full bg-amber-300/70" />
                <span className="size-1.5 rounded-full bg-emerald-400/70" />
                globeguide://sesion
              </span>
              <span>zsh</span>
            </div>

            <div className="space-y-4 p-5 font-mono text-[11px] leading-relaxed sm:p-6 sm:text-xs">
              <p className="text-emerald-200/90">
                <span className="text-emerald-400">$</span> globeguide --plan
              </p>
              <div className="space-y-1.5 text-globe-200/70">
                <p>
                  <span className="text-emerald-400/70">[1/4]</span> destino:{' '}
                  <span className="text-globe-50">Portoviejo, Manabí, Ecuador</span>
                </p>
                <p>
                  <span className="text-emerald-400/70">[2/4]</span> pregunta:{' '}
                  <span className="text-globe-50">
                    “¿Qué museos hay cerca y qué tiempo hará?”
                  </span>
                </p>
                <p>
                  <span className="text-emerald-400/70">[3/4]</span> herramientas:{' '}
                  <span className="text-globe-50">buscar_documentos · consultar_clima · buscar_lugares</span>
                </p>
                <p className="flex flex-wrap items-center gap-2">
                  <span className="text-emerald-400/70">[4/4]</span> respuesta:{' '}
                  <span className="text-emerald-200">lista</span>
                  <span className="rounded border border-emerald-300/20 bg-emerald-300/10 px-1.5 py-0.5 text-[9px] text-emerald-200/80">
                    3 fuentes
                  </span>
                </p>
              </div>
              <p className="text-emerald-200/60">
                <span className="text-emerald-400">$</span>{' '}
                <span className="landing-live inline-block h-3 w-1.5 translate-y-0.5 bg-emerald-300" />
              </p>
            </div>

            <div className="grid grid-cols-3 border-t border-emerald-300/15 font-mono text-[9px] tracking-[0.12em] text-globe-300/45 uppercase">
              {[
                ['rag', 'documentos'],
                ['tools', 'servicios'],
                ['memory', 'contexto'],
              ].map(([clave, valor]) => (
                <div
                  key={clave}
                  className="border-r border-emerald-300/10 px-3 py-2.5 last:border-r-0"
                >
                  <p className="text-emerald-300/70">{clave}</p>
                  <p className="mt-0.5">{valor}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="relative z-10 bg-sand-100 px-5 py-20 text-center text-globe-950 md:px-8">
        <pre
          aria-hidden="true"
          className="mx-auto font-mono text-[10px] leading-tight text-globe-400/70 sm:text-xs"
        >
          {`        .          *          .          .
   .            .          .            .
  ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~`}
        </pre>
        <h2 className="mx-auto mt-8 max-w-2xl text-4xl font-semibold tracking-tight md:text-5xl">
          Tu próximo destino empieza con una pregunta.
        </h2>
        <p className="mx-auto mt-4 max-w-xl text-base text-globe-600">
          Crea una cuenta, elige un lugar y deja que el guía consulte sus fuentes.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link
            to={entrar}
            className="group inline-flex items-center gap-2 rounded-full bg-globe-900 px-6 py-3 text-sm font-medium text-white transition-colors hover:bg-globe-800"
          >
            {autenticado ? 'Volver al panel' : 'Crear mi cuenta'}
            <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
          </Link>
          <Link
            to="/login"
            className="inline-flex items-center gap-2 rounded-full border border-globe-900/15 bg-white px-6 py-3 text-sm font-medium text-globe-800 transition-colors hover:bg-globe-50"
          >
            <MapPin className="size-4 text-globe-500" />
            Iniciar sesión
          </Link>
        </div>
      </section>

      <footer className="relative z-10 border-t border-globe-200/10 bg-[#04121a] px-5 py-6 md:px-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 font-mono text-[10px] tracking-[0.14em] text-globe-300/40 uppercase sm:flex-row">
          <span>GlobeGuide AI · 2026</span>
          <span className="flex items-center gap-4">
            <a href="#sistema" className="transition-colors hover:text-emerald-200">
              sistema
            </a>
            <a href="#flujo" className="transition-colors hover:text-emerald-200">
              flujo
            </a>
            <Link to="/health" className="transition-colors hover:text-emerald-200">
              /health
            </Link>
          </span>
        </div>
      </footer>
    </div>
  )
}
