import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Compass,
  Globe2,
  MapPin,
  MessageSquareText,
  Sun,
} from 'lucide-react'

import { useAuthStore } from '@/stores/authStore'
import { renderAsciiGlobe, rotationDegrees } from '@/utils/asciiGlobe'

const PILARES = [
  {
    icono: MapPin,
    titulo: 'Destinos reales',
    texto:
      'Catálogo de país, región y ciudad, o búsqueda libre de cualquier lugar del mundo con coordenadas de OpenStreetMap.',
  },
  {
    icono: BookOpen,
    titulo: 'Respuestas con fuentes',
    texto:
      'Sube guías y notas en PDF, TXT o Markdown. El guía cita el pasaje exacto que usó y no rellena huecos con invenciones.',
  },
  {
    icono: Sun,
    titulo: 'El tiempo, al día',
    texto:
      'Temperatura, lluvia y viento en vivo con Open-Meteo, para que el plan tenga sentido antes de salir de casa.',
  },
  {
    icono: MessageSquareText,
    titulo: 'Memoria de viaje',
    texto:
      'Cada conversación conserva su hilo. Vuelve días después y retoma el plan donde lo dejaste.',
  },
] as const

const PASOS = [
  {
    numero: '01',
    titulo: 'Elige el destino',
    texto: 'País, región y ciudad desde el catálogo, o cualquier rincón del mundo.',
  },
  {
    numero: '02',
    titulo: 'Pregunta sin formato',
    texto:
      '«¿Qué puedo hacer tres días en Portoviejo?». En tu idioma y con tus palabras.',
  },
  {
    numero: '03',
    titulo: 'El guía investiga',
    texto:
      'Combina tus documentos, el clima en vivo y lugares con artículo propio según la pregunta.',
  },
  {
    numero: '04',
    titulo: 'Lee y decide',
    texto:
      'Una respuesta clara, con las fuentes a la vista y un plan que puedes seguir.',
  },
] as const

const ANCHO_ESCRITORIO = 120
const ALTO_ESCRITORIO = 60
const ANCHO_COMPACTO = 64
const ALTO_COMPACTO = 36

function AsciiEarth() {
  // Arranca mirando al Atlántico: América a la izquierda, África y Europa a la
  // derecha, la vista de la Tierra que todo el mundo reconoce.
  const [rotacion, setRotacion] = useState(-0.5)
  const [ancho, setAncho] = useState(0)
  const [movimientoReducido, setMovimientoReducido] = useState(false)
  const contenedor = useRef<HTMLDivElement>(null)
  const arrastrando = useRef(false)
  const ultimoX = useRef(0)

  useEffect(() => {
    const mql = window.matchMedia('(prefers-reduced-motion: reduce)')
    const alCambiar = () => setMovimientoReducido(mql.matches)
    alCambiar()
    mql.addEventListener('change', alCambiar)
    return () => mql.removeEventListener('change', alCambiar)
  }, [])

  useEffect(() => {
    const elemento = contenedor.current
    if (!elemento) return
    const observador = new ResizeObserver(([entrada]) => {
      if (entrada) setAncho(entrada.contentRect.width)
    })
    observador.observe(elemento)
    return () => observador.disconnect()
  }, [])

  const compacto = ancho > 0 && ancho < 460
  const columnas = compacto ? ANCHO_COMPACTO : ANCHO_ESCRITORIO
  const filas = compacto ? ALTO_COMPACTO : ALTO_ESCRITORIO

  // El ancho de un carácter monoespaciado ronda 0.6 em; se deja margen para
  // que la rejilla nunca desborde la tarjeta.
  const tamanoFuente =
    ancho > 0 ? Math.min(11, Math.max(3.2, ancho / (columnas * 0.64))) : 5

  const fotograma = useMemo(
    () => renderAsciiGlobe(rotacion, columnas, filas),
    [rotacion, columnas, filas],
  )

  useEffect(() => {
    if (movimientoReducido) return

    let raf = 0
    let ultimo = 0
    const animar = (tiempo: number) => {
      if (!arrastrando.current && tiempo - ultimo > 80) {
        ultimo = tiempo
        setRotacion((actual) => actual + 0.02)
      }
      raf = requestAnimationFrame(animar)
    }
    raf = requestAnimationFrame(animar)
    return () => cancelAnimationFrame(raf)
  }, [movimientoReducido])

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
      // El puntero ya se había liberado (por ejemplo, al salir de la ventana).
    }
  }

  function alTeclear(evento: React.KeyboardEvent<HTMLDivElement>) {
    if (evento.key === 'ArrowLeft') {
      evento.preventDefault()
      setRotacion((actual) => actual + 0.12)
    } else if (evento.key === 'ArrowRight') {
      evento.preventDefault()
      setRotacion((actual) => actual - 0.12)
    }
  }

  const grados = rotationDegrees(rotacion)
  const longitud = (grados > 180 ? 360 - grados : grados).toFixed(1)
  const hemisferio = grados > 180 ? 'O' : 'E'

  return (
    <figure className="relative overflow-hidden rounded-[2rem] border border-globe-900/10 bg-gradient-to-br from-white via-globe-50/60 to-sand-100 p-5 shadow-[0_30px_70px_-50px_rgba(29,63,89,0.6)] sm:p-6">
      <div className="relative flex items-center justify-between gap-3 text-[11px] text-globe-500">
        <span className="inline-flex items-center gap-1.5">
          <Compass className="size-3.5" aria-hidden="true" />
          Arrastra para girar
        </span>
        <span className="font-mono tabular-nums text-globe-600">
          {longitud}° {hemisferio}
        </span>
      </div>

      <div
        ref={contenedor}
        role="group"
        tabIndex={0}
        aria-label="Globo terráqueo en arte ASCII. Arrastra con el puntero o usa las flechas del teclado para girarlo."
        className="relative mt-3 flex cursor-grab touch-none select-none justify-center outline-none focus-visible:ring-2 focus-visible:ring-globe-400/60 focus-visible:ring-offset-4 focus-visible:ring-offset-transparent active:cursor-grabbing"
        onPointerDown={alPulsar}
        onPointerMove={alMover}
        onPointerUp={alSoltar}
        onPointerCancel={alSoltar}
        onKeyDown={alTeclear}
      >
        <div className="relative" style={{ fontSize: `${tamanoFuente}px` }}>
          {/* El planeta mantiene su cara nocturna; la tarjeta que lo enmarca
              sigue el lenguaje claro del resto de la página. */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 rounded-full bg-[radial-gradient(circle_at_36%_30%,#123345,#0a1d29_68%,#071620_100%)] shadow-[0_24px_50px_-30px_rgba(7,22,31,0.75)]"
          />
          <pre aria-hidden="true" className="ascii-globe ascii-globe--ocean relative">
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

      <figcaption className="relative mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-globe-900/10 pt-3 text-[11px] text-globe-500">
        <span>El mundo, dibujado con caracteres</span>
        <span>Natural Earth 1:110m</span>
      </figcaption>
    </figure>
  )
}

export default function Landing() {
  const autenticado = useAuthStore((estado) => estado.isAuthenticated)
  const entrar = autenticado ? '/dashboard' : '/register'

  return (
    <div className="min-h-screen bg-sand-50 text-globe-950">
      <div className="relative overflow-hidden">
        <div className="pointer-events-none absolute -left-40 -top-32 size-[32rem] rounded-full bg-globe-100/70 blur-[120px]" />
        <div className="pointer-events-none absolute -right-40 top-24 size-[26rem] rounded-full bg-sand-200/60 blur-[110px]" />

        <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-6 md:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="grid size-9 place-items-center rounded-full bg-globe-900 text-white">
              <Globe2 className="size-[18px]" aria-hidden="true" />
            </span>
            <span className="font-display text-lg font-semibold tracking-tight text-globe-950">
              GlobeGuide <span className="text-globe-500">AI</span>
            </span>
          </Link>

          <nav className="flex items-center gap-1 sm:gap-2">
            <a
              href="#producto"
              className="hidden rounded-full px-3 py-2 text-sm text-globe-600 transition-colors hover:text-globe-900 md:inline"
            >
              Producto
            </a>
            <a
              href="#como-funciona"
              className="hidden rounded-full px-3 py-2 text-sm text-globe-600 transition-colors hover:text-globe-900 sm:inline"
            >
              Cómo funciona
            </a>
            <Link
              to="/health"
              className="hidden rounded-full px-3 py-2 text-sm text-globe-600 transition-colors hover:text-globe-900 lg:inline"
            >
              Estado
            </Link>

            {autenticado ? (
              <Link
                to="/dashboard"
                className="rounded-full bg-globe-900 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-globe-800"
              >
                Abrir mi panel
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-full px-3 py-2 text-sm text-globe-700 transition-colors hover:bg-white/70 hover:text-globe-900"
                >
                  Entrar
                </Link>
                <Link
                  to="/register"
                  className="rounded-full bg-globe-900 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-globe-800"
                >
                  Crear cuenta
                </Link>
              </>
            )}
          </nav>
        </header>

        <main className="relative z-10 mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-6 md:px-8 lg:grid-cols-[1.02fr_0.98fr] lg:gap-14 lg:pt-12 lg:pb-28">
          <section>
            <p className="inline-flex items-center gap-2 rounded-full border border-globe-900/10 bg-white/70 px-3.5 py-1.5 text-xs text-globe-700">
              <MapPin className="size-3.5 text-globe-500" aria-hidden="true" />
              Guía turístico con inteligencia artificial
            </p>

            <h1 className="mt-6 font-display text-5xl leading-[1.02] font-semibold tracking-tight text-globe-950 sm:text-6xl">
              El mundo,
              <br />
              <span className="text-globe-600">a tu ritmo.</span>
            </h1>

            <p className="mt-6 max-w-xl text-base leading-relaxed text-globe-700 md:text-lg">
              GlobeGuide AI es un guía de viaje que recuerda. Combina tus
              documentos, el clima del momento y lugares reales, y te dice
              siempre de dónde sale cada respuesta.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                to={entrar}
                className="group inline-flex items-center gap-2 rounded-full bg-globe-900 px-6 py-3 text-sm font-medium text-white transition-colors hover:bg-globe-800"
              >
                {autenticado ? 'Abrir mi panel' : 'Empezar a explorar'}
                <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
              <a
                href="#como-funciona"
                className="inline-flex items-center gap-2 rounded-full border border-globe-900/15 bg-white/60 px-6 py-3 text-sm font-medium text-globe-800 transition-colors hover:bg-white"
              >
                <Compass className="size-4 text-globe-500" aria-hidden="true" />
                Ver cómo funciona
              </a>
            </div>

            <p className="mt-4 text-xs text-globe-500">
              Sin datos inventados · Open-Meteo, OpenStreetMap y Wikipedia en vivo
            </p>

            <ul className="mt-10 grid max-w-xl gap-3 border-t border-globe-900/10 pt-6 text-sm text-globe-600 sm:grid-cols-3">
              <li className="flex items-center gap-2">
                <MessageSquareText className="size-4 shrink-0 text-globe-400" aria-hidden="true" />
                Conversaciones con memoria
              </li>
              <li className="flex items-center gap-2">
                <MapPin className="size-4 shrink-0 text-globe-400" aria-hidden="true" />
                Lugares reales
              </li>
              <li className="flex items-center gap-2">
                <BookOpen className="size-4 shrink-0 text-globe-400" aria-hidden="true" />
                Fuentes a la vista
              </li>
            </ul>
          </section>

          <section aria-label="Globo terráqueo en arte ASCII">
            <AsciiEarth />
          </section>
        </main>
      </div>

      <section
        id="producto"
        className="border-t border-globe-900/5 bg-sand-50 px-5 py-20 md:px-8 lg:py-28"
      >
        <div className="mx-auto max-w-6xl">
          <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr] lg:items-end">
            <div>
              <p className="text-xs font-medium tracking-[0.18em] text-globe-500 uppercase">
                Qué hace
              </p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-globe-950 sm:text-4xl">
                Un guía que conoce
                <br />
                el destino.
              </h2>
            </div>
            <p className="max-w-2xl text-base leading-relaxed text-globe-700 lg:justify-self-end">
              Cuatro piezas trabajan juntas: un catálogo de lugares reales, tus
              documentos, el clima en vivo y la memoria de la conversación. El
              guía decide qué consultar y lo enseña en cada respuesta.
            </p>
          </div>

          <div className="mt-12 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {PILARES.map((pilar) => {
              const Icono = pilar.icono
              return (
                <article
                  key={pilar.titulo}
                  className="group rounded-2xl border border-globe-900/10 bg-white p-6 transition-all hover:-translate-y-0.5 hover:border-globe-400/40 hover:shadow-[0_18px_40px_-30px_rgba(29,63,89,0.5)]"
                >
                  <span className="grid size-10 place-items-center rounded-xl bg-globe-50 text-globe-600 transition-colors group-hover:bg-globe-100 group-hover:text-globe-700">
                    <Icono className="size-5" aria-hidden="true" />
                  </span>
                  <h3 className="mt-5 text-base font-semibold text-globe-950">
                    {pilar.titulo}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-globe-600">
                    {pilar.texto}
                  </p>
                </article>
              )
            })}
          </div>
        </div>
      </section>

      <section
        id="como-funciona"
        className="border-t border-globe-900/5 bg-white px-5 py-20 md:px-8 lg:py-28"
      >
        <div className="mx-auto grid max-w-6xl gap-14 lg:grid-cols-[0.92fr_1.08fr] lg:items-center">
          <div>
            <p className="text-xs font-medium tracking-[0.18em] text-globe-500 uppercase">
              Cómo funciona
            </p>
            <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-globe-950 sm:text-4xl">
              Cuatro pasos,
              <br />
              cero cajas negras.
            </h2>
            <p className="mt-5 max-w-lg text-base leading-relaxed text-globe-700">
              El guía no adivina: elige entre tus documentos y servicios en
              vivo, y devuelve el rastro de lo que usó. Si no encuentra un dato,
              lo dice.
            </p>

            <ol className="mt-10 space-y-6">
              {PASOS.map((paso) => (
                <li key={paso.numero} className="flex gap-4">
                  <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border border-globe-900/10 text-xs font-medium text-globe-600">
                    {paso.numero}
                  </span>
                  <div>
                    <h3 className="text-base font-semibold text-globe-950">
                      {paso.titulo}
                    </h3>
                    <p className="mt-1 text-sm leading-relaxed text-globe-600">
                      {paso.texto}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </div>

          <div className="rounded-[1.75rem] border border-globe-900/10 bg-sand-50/70 p-3 shadow-[0_30px_80px_-60px_rgba(29,63,89,0.7)] sm:p-4">
            <div className="overflow-hidden rounded-[1.4rem] bg-white">
              <div className="flex items-center justify-between gap-3 border-b border-globe-900/10 px-5 py-4">
                <div className="flex items-center gap-2.5">
                  <span className="grid size-8 place-items-center rounded-full bg-globe-100 text-globe-700">
                    <MapPin className="size-4" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-sm font-medium text-globe-950">
                      Portoviejo
                    </p>
                    <p className="text-[11px] text-globe-500">
                      Manabí, Ecuador
                    </p>
                  </div>
                </div>
                <span className="rounded-full bg-sand-100 px-3 py-1 text-[11px] text-sand-800">
                  Plan de 3 días
                </span>
              </div>

              <div className="space-y-4 p-5">
                <p className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-globe-900 px-4 py-3 text-sm leading-relaxed text-white">
                  ¿Qué puedo hacer tres días y qué tiempo hará?
                </p>

                <div className="max-w-[92%] space-y-3 rounded-2xl rounded-bl-md bg-globe-50/70 px-4 py-3">
                  <p className="text-sm leading-relaxed text-globe-800">
                    Con 27 °C y cielo despejado, te propongo empezar por el
                    centro histórico, dejar la tarde para la playa y guardar el
                    tercer día para una ruta corta por los alrededores.
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {['Clima · 27 °C', 'Guía de Manabí', '3 lugares'].map(
                      (fuente) => (
                        <span
                          key={fuente}
                          className="rounded-full border border-globe-900/10 bg-white px-2.5 py-1 text-[11px] text-globe-600"
                        >
                          {fuente}
                        </span>
                      ),
                    )}
                  </div>
                </div>
              </div>

              <div className="border-t border-globe-900/10 px-5 py-3.5">
                <div className="flex items-center justify-between gap-3 rounded-full bg-sand-50 px-4 py-2.5 text-sm text-globe-400">
                  Escribe tu pregunta…
                  <span className="grid size-7 place-items-center rounded-full bg-globe-900 text-white">
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="border-t border-globe-900/5 bg-gradient-to-b from-sand-100 to-sand-50 px-5 py-20 text-center md:px-8 lg:py-24">
        <div className="mx-auto max-w-2xl">
          <p className="text-xs font-medium tracking-[0.18em] text-globe-500 uppercase">
            Empieza hoy
          </p>
          <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-globe-950 sm:text-4xl">
            Tu próximo destino empieza con una pregunta.
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-base leading-relaxed text-globe-700">
            Crea una cuenta, elige un lugar y deja que el guía consulte sus
            fuentes. Todo lo que leas podrás comprobarlo.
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
              <MapPin className="size-4 text-globe-500" aria-hidden="true" />
              Iniciar sesión
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-globe-900/10 bg-sand-50 px-5 py-7 md:px-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 text-xs text-globe-500 sm:flex-row">
          <span>GlobeGuide AI · 2026</span>
          <span className="flex flex-wrap items-center justify-center gap-5">
            <a href="#producto" className="transition-colors hover:text-globe-800">
              Producto
            </a>
            <a
              href="#como-funciona"
              className="transition-colors hover:text-globe-800"
            >
              Cómo funciona
            </a>
            <Link to="/health" className="transition-colors hover:text-globe-800">
              Estado del servicio
            </Link>
          </span>
        </div>
      </footer>
    </div>
  )
}
