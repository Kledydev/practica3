import { LAND_MASK, LAND_MASK_HEIGHT, LAND_MASK_WIDTH } from '@/utils/landMask'

/**
 * Globo terráqueo en arte ASCII.
 *
 * La rejilla del mapa (Natural Earth 1:110m) se proyecta sobre una esfera
 * ortográfica y se gira alrededor del eje vertical. Para cada celda se
 * calcula su normal, se ilumina desde arriba a la izquierda y se elige un
 * carácter según la intensidad. El resultado son tres capas de texto que la
 * página superpone: estrellas, océano y tierra.
 */

const LAND_GLYPHS = '.,:;+*#%@'
const OCEAN_GLYPHS = ' .·~'

// Luz normalizada desde arriba-izquierda y ligeramente hacia el espectador.
const LIGHT = [-0.42, -0.55, 0.72] as const
const LIGHT_LENGTH = Math.hypot(...LIGHT)
const LIGHT_X = LIGHT[0] / LIGHT_LENGTH
const LIGHT_Y = LIGHT[1] / LIGHT_LENGTH
const LIGHT_Z = LIGHT[2] / LIGHT_LENGTH

export interface AsciiGlobeFrame {
  /** Estrellas del fondo, con espacios donde va el globo. */
  stars: string
  /** Caracteres de océano y atmósfera. */
  ocean: string
  /** Caracteres de tierra. */
  land: string
}

const STAR_CACHE = new Map<string, string>()

function mulberry32(seed: number): () => number {
  let estado = seed >>> 0
  return () => {
    estado = (estado + 0x6d2b79f5) >>> 0
    let t = estado
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function buildStars(width: number, height: number): string {
  const clave = `${width}x${height}`
  const cacheado = STAR_CACHE.get(clave)
  if (cacheado !== undefined) return cacheado

  const aleatorio = mulberry32(0x9e3779b9)
  const filas: string[] = []
  for (let fila = 0; fila < height; fila += 1) {
    let linea = ''
    for (let columna = 0; columna < width; columna += 1) {
      const nx = (columna - (width - 1) / 2) / height
      const ny = (fila - (height - 1) / 2) / (height / 2)
      const fueraDelGlobo = nx * nx + ny * ny > 1.02
      if (!fueraDelGlobo) {
        linea += ' '
        continue
      }
      const dado = aleatorio()
      if (dado < 0.006) linea += '*'
      else if (dado < 0.018) linea += '+'
      else if (dado < 0.04) linea += '·'
      else linea += ' '
    }
    filas.push(linea)
  }

  const resultado = filas.join('\n')
  STAR_CACHE.set(clave, resultado)
  return resultado
}

function normalizarGrados(valor: number): number {
  return ((valor % 360) + 360) % 360
}

/**
 * Genera un fotograma del globo para un ángulo de rotación (en radianes).
 */
export function renderAsciiGlobe(
  rotation: number,
  width = 100,
  height = 48,
): AsciiGlobeFrame {
  const centroX = (width - 1) / 2
  const centroY = (height - 1) / 2
  const radioColumnas = height
  const radioFilas = height / 2

  const seno = Math.sin(rotation)
  const coseno = Math.cos(rotation)

  const filasTierra: string[] = []
  const filasOceano: string[] = []

  for (let fila = 0; fila < height; fila += 1) {
    let lineaTierra = ''
    let lineaOceano = ''

    for (let columna = 0; columna < width; columna += 1) {
      const nx = (columna - centroX) / radioColumnas
      const ny = (fila - centroY) / radioFilas
      const r2 = nx * nx + ny * ny

      // Atmósfera: un anillo tenue un poco fuera del limbo del planeta.
      if (r2 > 1.0) {
        lineaTierra += ' '
        lineaOceano += r2 < 1.045 ? '·' : ' '
        continue
      }

      const z = Math.sqrt(Math.max(0, 1 - r2))
      const latitud = Math.asin(Math.max(-1, Math.min(1, -ny)))

      // Rotación alrededor del eje vertical: se pasa del espacio de pantalla
      // al espacio del mapa y se obtiene la longitud del punto visible.
      const mundoX = nx * coseno + z * seno
      const mundoZ = -nx * seno + z * coseno
      const longitud = Math.atan2(mundoX, mundoZ)

      const filaMapa = Math.min(
        LAND_MASK_HEIGHT - 1,
        Math.max(
          0,
          Math.floor(((Math.PI / 2 - latitud) / Math.PI) * LAND_MASK_HEIGHT),
        ),
      )
      const columnaMapa =
        ((Math.floor(((normalizarGrados((longitud * 180) / Math.PI) / 360) * LAND_MASK_WIDTH) %
          LAND_MASK_WIDTH) +
          LAND_MASK_WIDTH) %
          LAND_MASK_WIDTH)

      const esTierra = LAND_MASK[filaMapa]?.[columnaMapa] === '#'

      const lambert = Math.max(
        0,
        nx * LIGHT_X + ny * LIGHT_Y + z * LIGHT_Z,
      )
      const sombra = Math.min(
        1,
        Math.max(0, 0.18 + 0.95 * lambert * (0.35 + 0.65 * z)),
      )

      if (esTierra) {
        const indice = Math.min(
          LAND_GLYPHS.length - 1,
          Math.floor(sombra * LAND_GLYPHS.length),
        )
        lineaTierra += LAND_GLYPHS[indice] ?? '.'
        lineaOceano += ' '
      } else {
        const indice = Math.min(
          OCEAN_GLYPHS.length - 1,
          Math.floor(Math.min(1, sombra * 1.5) * OCEAN_GLYPHS.length),
        )
        lineaTierra += ' '
        lineaOceano += OCEAN_GLYPHS[indice] ?? ' '
      }
    }

    filasTierra.push(lineaTierra)
    filasOceano.push(lineaOceano)
  }

  return {
    stars: buildStars(width, height),
    ocean: filasOceano.join('\n'),
    land: filasTierra.join('\n'),
  }
}

/** Longitud visible en grados, normalizada a 0–360. */
export function rotationDegrees(rotation: number): number {
  return normalizarGrados((rotation * 180) / Math.PI)
}
