import { useRef, useState } from 'react'

import {
  useDeleteDocument,
  useDocumentStats,
  useDocuments,
  useUploadDocument,
} from '@/hooks/useDocuments'
import { useDestinationStore } from '@/stores/destinationStore'
import { ApiError } from '@/services/apiClient'
import { TOURISM_CATEGORIES, type KnowledgeDocument } from '@/types/api'

const FORMATOS_ACEPTADOS = ['.pdf', '.txt', '.md', '.markdown']
const TAMANO_MAXIMO_MB = 10

/**
 * Administracion de la base de conocimientos.
 *
 * Permite subir documentos turisticos (PDF o TXT), indicar su ubicacion
 * geografica y su categoria, y ver los documentos ya indexados con su
 * numero de fragmentos.
 */
export default function Documents() {
  const [archivo, setArchivo] = useState<File | null>(null)
  const [categoria, setCategoria] = useState<string>('general')
  const [error, setError] = useState<string | null>(null)
  const [exito, setExito] = useState<string | null>(null)
  const inputArchivo = useRef<HTMLInputElement>(null)

  const destino = useDestinationStore((estado) => estado.destination)
  const { data: documentos, isLoading } = useDocuments()
  const { data: resumen } = useDocumentStats()
  const subir = useUploadDocument()
  const borrar = useDeleteDocument()

  function elegirArchivo(archivoElegido: File | null) {
    setError(null)
    setExito(null)

    if (!archivoElegido) {
      setArchivo(null)
      return
    }

    const punto = archivoElegido.name.lastIndexOf('.')
    const extension = punto >= 0 ? archivoElegido.name.slice(punto).toLowerCase() : ''

    if (!FORMATOS_ACEPTADOS.includes(extension)) {
      setError(
        `Formato no admitido: "${extension || 'sin extension'}". Se aceptan ${FORMATOS_ACEPTADOS.join(', ')}.`,
      )
      setArchivo(null)
      return
    }

    if (archivoElegido.size > TAMANO_MAXIMO_MB * 1024 * 1024) {
      setError(`El archivo supera los ${TAMANO_MAXIMO_MB} MB.`)
      setArchivo(null)
      return
    }

    setArchivo(archivoElegido)
  }

  function enviar() {
    if (!archivo) return

    setError(null)
    setExito(null)

    subir.mutate(
      {
        file: archivo,
        title: archivo.name.replace(/\.[^.]+$/, ''),
        country_code: destino.country_code ?? undefined,
        country: destino.country ?? undefined,
        region: destino.region ?? undefined,
        city: destino.city ?? undefined,
        category: categoria,
        language: 'es',
        source: 'carga desde la interfaz',
      },
      {
        onSuccess: (resultado) => {
          setExito(
            `Documento indexado: ${resultado.chunks_created} fragmento(s) vectorizados en la base de conocimientos.`,
          )
          setArchivo(null)
          if (inputArchivo.current) inputArchivo.current.value = ''
        },
        onError: (excepcion) => {
          setError(
            excepcion instanceof ApiError
              ? excepcion.message
              : 'No se pudo subir el documento.',
          )
        },
      },
    )
  }

  function eliminar(documento: KnowledgeDocument) {
    setError(null)
    setExito(null)
    borrar.mutate(documento.id, {
      onSuccess: () => setExito(`"${documento.title}" eliminado de la base de conocimientos.`),
      onError: (excepcion) =>
        setError(
          excepcion instanceof ApiError ? excepcion.message : 'No se pudo eliminar el documento.',
        ),
    })
  }

  return (
    <div className="bg-hero-gradient min-h-screen px-4 py-10">
      <div className="mx-auto w-full max-w-5xl space-y-8">
        <header>
          <h1 className="text-globe-900 text-3xl font-bold">Base de conocimientos</h1>
          <p className="text-globe-700 mt-2">
            Sube documentos turisticos para que el agente cite informacion verificada de tu
            destino en lugar de responder solo con conocimiento general.
          </p>
        </header>

        {resumen && (
          <section className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-4">
              {[
                { etiqueta: 'Documentos', valor: resumen.documents },
                { etiqueta: 'Fragmentos', valor: resumen.chunks },
                { etiqueta: 'Paises', valor: Object.keys(resumen.by_country).length },
                { etiqueta: 'Categorias', valor: Object.keys(resumen.by_category).length },
              ].map((item) => (
                <div key={item.etiqueta} className="bg-white rounded-2xl px-5 py-4 shadow-sm">
                  <p className="text-globe-500 text-xs font-semibold tracking-wide uppercase">
                    {item.etiqueta}
                  </p>
                  <p className="text-globe-900 mt-1 text-2xl font-semibold">{item.valor}</p>
                </div>
              ))}
            </div>

            {Object.keys(resumen.by_country).length > 0 && (
              <div className="bg-white flex flex-wrap items-center gap-3 rounded-2xl px-6 py-4 shadow-sm">
                <span className="text-globe-500 text-xs font-semibold tracking-wide uppercase">
                  Por pais
                </span>
                {Object.entries(resumen.by_country).map(([pais, total]) => (
                  <span
                    key={pais}
                    className="bg-globe-50 text-globe-800 rounded-full px-3 py-1 text-sm"
                  >
                    {pais} <span className="text-globe-500">{total}</span>
                  </span>
                ))}
              </div>
            )}
          </section>
        )}

        {/* --- Subida --- */}
        <section className="bg-white rounded-2xl px-6 py-6 shadow-sm">
          <h2 className="text-globe-800 mb-4 text-sm font-semibold tracking-wide uppercase">
            Subir un documento
          </h2>

          <div className="bg-globe-50 rounded-xl border-2 border-dashed border-globe-200 px-6 py-8 text-center">
            <input
              ref={inputArchivo}
              id="archivo"
              type="file"
              accept={FORMATOS_ACEPTADOS.join(',')}
              onChange={(e) => elegirArchivo(e.target.files?.[0] ?? null)}
              className="text-globe-700 file:bg-globe-600 file:border-0 file:rounded-full file:px-4 file:py-2 file:text-sm file:text-white hover:file:bg-globe-700 w-full cursor-pointer text-sm"
            />
            <p className="text-globe-500 mt-3 text-xs">
              PDF, TXT o Markdown. Maximo {TAMANO_MAXIMO_MB} MB.
            </p>
          </div>

          {archivo && (
            <p className="text-globe-800 mt-4 text-sm">
              Archivo seleccionado: <span className="font-medium">{archivo.name}</span> (
              {(archivo.size / 1024).toFixed(1)} KB)
            </p>
          )}

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="categoria" className="text-globe-800 mb-1 block text-sm font-medium">
                Categoria
              </label>
              <select
                id="categoria"
                value={categoria}
                onChange={(e) => setCategoria(e.target.value)}
                className="focus:ring-globe-500 w-full rounded-xl border border-globe-200 bg-white px-4 py-2.5 focus:ring-2 focus:outline-none"
              >
                {TOURISM_CATEGORIES.map((valor) => (
                  <option key={valor} value={valor}>
                    {valor}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <p className="text-globe-800 mb-1 text-sm font-medium">Ubicacion asignada</p>
              <p className="text-globe-600 rounded-xl border border-globe-200 px-4 py-2.5 text-sm">
                {[destino.city, destino.region, destino.country].filter(Boolean).join(' > ') ||
                  'Sin destino (se guardara a nivel global)'}
              </p>
            </div>
          </div>

          {error && (
            <p className="mt-4 rounded-xl bg-red-100 px-4 py-3 text-sm text-red-800">{error}</p>
          )}
          {exito && (
            <p className="mt-4 rounded-xl bg-emerald-100 px-4 py-3 text-sm text-emerald-800">
              {exito}
            </p>
          )}

          <button
            onClick={enviar}
            disabled={!archivo || subir.isPending}
            className="bg-globe-600 hover:bg-globe-700 disabled:opacity-50 mt-5 rounded-xl px-6 py-3 font-medium text-white transition-colors"
          >
            {subir.isPending ? 'Indexando...' : 'Indexar documento'}
          </button>
        </section>

        {/* --- Listado --- */}
        <section>
          <h2 className="text-globe-800 mb-4 text-sm font-semibold tracking-wide uppercase">
            Documentos indexados
          </h2>

          {isLoading ? (
            <p className="text-globe-600">Cargando documentos...</p>
          ) : documentos && documentos.length > 0 ? (
            <div className="space-y-3">
              {documentos.map((documento) => (
                <div
                  key={documento.id}
                  className="bg-white flex flex-wrap items-center justify-between gap-4 rounded-2xl px-6 py-4 shadow-sm"
                >
                  <div className="min-w-0">
                    <p className="text-globe-900 truncate font-semibold">{documento.title}</p>
                    <p className="text-globe-600 mt-1 text-sm">
                      {[documento.city, documento.region, documento.country]
                        .filter(Boolean)
                        .join(' > ') || 'sin ubicacion'}
                      {' · '}
                      {documento.category} · {documento.chunk_count} fragmento(s) ·{' '}
                      {documento.language}
                    </p>
                  </div>

                  <button
                    onClick={() => eliminar(documento)}
                    disabled={borrar.isPending}
                    className="text-red-700 hover:bg-red-50 rounded-full px-4 py-2 text-sm font-medium transition-colors"
                  >
                    Eliminar
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="bg-white rounded-2xl px-6 py-8 text-center text-globe-600 shadow-sm">
              Todavia no hay documentos. Sube el primero para que el agente pueda citar
              informacion verificada.
            </p>
          )}
        </section>
      </div>
    </div>
  )
}
