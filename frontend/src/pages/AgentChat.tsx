import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import { useAgent } from '@/hooks/useAgent'
import type { AgentSource, ToolCall } from '@/types/agent'

const PREGUNTAS_SUGERIDAS = [
  '¿Qué tiempo hace hoy aquí?',
  '¿Qué lugares turísticos puedo visitar en esta ciudad?',
  '¿Qué platos típicos debería probar?',
  '¿Qué puedo hacer durante tres días?',
]

/**
 * Conversacion de prueba con el agente turistico.
 *
 * Permite comprobar el comportamiento del agente antes de que exista el
 * chat definitivo (FASE 8):prompt de sistema, uso de herramientas,
 * distincion de fuentes y contexto geografico.
 */
export default function AgentChat() {
  const [pregunta, setPregunta] = useState('')
  const [respuesta, setRespuesta] = useState<string | null>(null)
  const [llamadas, setLlamadas] = useState<ToolCall[]>([])
  const [fuentes, setFuentes] = useState<AgentSource[]>([])
  const { mutate, isPending, error } = useAgent()

  const destino = {
    country_code: 'EC',
    country: 'Ecuador',
    region: 'Manabí',
    city: 'Portoviejo',
  }

  function preguntar(texto: string) {
    const mensaje = texto.trim()
    if (!mensaje || isPending) return

    setPregunta(mensaje)
    mutate(
      { message: mensaje, ...destino },
      {
        onSuccess: (resultado) => {
          setRespuesta(resultado.content)
          setLlamadas(resultado.tool_calls)
          setFuentes(resultado.sources)
        },
      },
    )
  }

  return (
    <div className="bg-hero-gradient min-h-screen px-4 py-10">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-6">
        <header className="text-center">
          <h1 className="text-globe-900 text-4xl font-bold">Agente turistico</h1>
          <p className="text-globe-700 mt-2">
            Contexto activo: Portoviejo, Manabí, Ecuador
          </p>
        </header>

        <div className="flex flex-wrap justify-center gap-2">
          {PREGUNTAS_SUGERIDAS.map((sugerencia) => (
            <button
              key={sugerencia}
              onClick={() => preguntar(sugerencia)}
              disabled={isPending}
              className="bg-white/70 hover:bg-white text-globe-800 disabled:opacity-50 rounded-full px-4 py-2 text-sm shadow-sm transition-colors"
            >
              {sugerencia}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            preguntar(pregunta)
          }}
          className="flex gap-2"
        >
          <input
            value={pregunta}
            onChange={(e) => setPregunta(e.target.value)}
            placeholder="Escribe tu pregunta al guia turistico..."
            className="bg-white focus:ring-globe-500 flex-1 rounded-xl px-4 py-3 shadow-sm focus:ring-2 focus:outline-none"
            disabled={isPending}
          />
          <button
            type="submit"
            disabled={isPending || !pregunta.trim()}
            className="bg-globe-600 hover:bg-globe-700 disabled:opacity-50 rounded-xl px-6 py-3 font-medium text-white transition-colors"
          >
            {isPending ? 'Consultando...' : 'Enviar'}
          </button>
        </form>

        {error && (
          <div className="rounded-xl bg-red-100 px-5 py-4 text-red-800">
            <p className="font-medium">No se pudo contactar con el agente</p>
            <p className="mt-1 text-sm">
              {error instanceof Error ? error.message : 'Error desconocido'}
            </p>
          </div>
        )}

        {isPending && (
          <div className="bg-white/70 rounded-xl px-5 py-6 text-globe-700">
            El guia esta consultando sus fuentes...
          </div>
        )}

        {respuesta && !isPending && (
          <>
            <div className="bg-white rounded-2xl px-6 py-5 shadow-sm">
              <p className="text-globe-600 mb-2 text-xs font-semibold tracking-wide uppercase">
                GlobeGuide
              </p>
              <div className="text-globe-900 leading-relaxed">
                {/* El agente responde en markdown: listas, negritas y tablas */}
                <Markdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    p: ({ children }) => <p className="mb-3 last:mb-0">{children}</p>,
                    ul: ({ children }) => (
                      <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">
                        {children}
                      </ul>
                    ),
                    ol: ({ children }) => (
                      <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">
                        {children}
                      </ol>
                    ),
                    strong: ({ children }) => (
                      <strong className="text-globe-900 font-semibold">{children}</strong>
                    ),
                    a: ({ children, href }) => (
                      <a
                        href={href}
                        target="_blank"
                        rel="noreferrer"
                        className="text-globe-600 underline hover:text-globe-800"
                      >
                        {children}
                      </a>
                    ),
                  }}
                >
                  {respuesta}
                </Markdown>
              </div>
            </div>

            {llamadas.length > 0 && (
              <div className="bg-white/70 rounded-2xl px-6 py-5">
                <h2 className="text-globe-700 mb-3 text-sm font-semibold tracking-wide uppercase">
                  Herramientas utilizadas
                </h2>
                <ul className="space-y-3">
                  {llamadas.map((llamada, indice) => (
                    <li key={indice} className="border-globe-200 border-l-2 pl-3">
                      <p className="text-globe-900 font-medium">
                        {llamada.name}
                        {llamada.is_error && (
                          <span className="text-red-600 ml-2 text-xs">(error)</span>
                        )}
                      </p>
                      <p className="text-globe-600 mt-1 font-mono text-xs">
                        {JSON.stringify(llamada.input)}
                      </p>
                      <p className="text-globe-700 mt-1 text-sm">{llamada.output}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {fuentes.length > 0 && (
              <div className="bg-white/70 rounded-2xl px-6 py-5">
                <h2 className="text-globe-700 mb-3 text-sm font-semibold tracking-wide uppercase">
                  Fuentes
                </h2>
                <ul className="space-y-2">
                  {fuentes.map((fuente, indice) => (
                    <li key={indice} className="text-globe-800 text-sm">
                      <span className="bg-globe-100 text-globe-700 mr-2 rounded px-2 py-0.5 text-xs">
                        {fuente.kind}
                      </span>
                      {fuente.title}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
