import { LAND_MASK, LAND_MASK_HEIGHT, LAND_MASK_WIDTH } from '@/utils/landMask'

/**
 * Globo terráqueo en arte ASCII.
 *
 * La rejilla del mapa (Natural Earth 1:110m) se proyecta sobre una esfera
 * ortográfica y se gira alrededor del eje vertical. Para cada celda se
 * calcula su normal, se ilumina desde arriba a la izquierda y se elige un
 * carácter según la luz recibida. El resultado son dos capas de texto que la
 * portada superpone: océano y tierra.
 */

const LAND_GLYPHS = '+=*#%@'
const OCEAN_GLYPHS = ' ·'

// Luz normalizada desde arriba-izquierda y ligeramente hacia el espectador.
const LIGHT = [-0.42, -0.55, 0.72] as const
const LIGHT_LENGTH = Math.hypot(...LIGHT)
const LIGHT_X = LIGHT[0] / LIGHT_LENGTH
const LIGHT_Y = LIGHT[1] / LIGHT_LENGTH
const LIGHT_Z = LIGHT[2] / LIGHT_LENGTH

export interface AsciiGlobeFrame {
  /** Caracteres de océano. */
  ocean: string
  /** Caracteres de tierra. */
  land: string
}

function normalizarGrados(valor: number): number {
  return ((valor % 360) + 360) % 360
}

/**
 * Genera un fotograma del globo para un ángulo de rotación (en radianes).
 */
export function renderAsciiGlobe(
  rotation: number,
  width = 120,
  height = 60,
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

      // Fuera del limbo del planeta solo hay fondo.
      if (r2 > 1) {
        lineaTierra += ' '
        lineaOceano += ' '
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
      // El mapa empieza en -180°, no en 0°: sin sumar 180 el globo muestra el
      // hemisferio opuesto al que anuncia la longitud.
      const columnaMapa =
        Math.floor(
          (normalizarGrados((longitud * 180) / Math.PI + 180) / 360) *
            LAND_MASK_WIDTH,
        ) % LAND_MASK_WIDTH

      const esTierra = LAND_MASK[filaMapa]?.[columnaMapa] === '#'

      const lambert = Math.max(0, nx * LIGHT_X + ny * LIGHT_Y + z * LIGHT_Z)
      const luz = Math.min(
        1,
        Math.max(0, 0.2 + 0.95 * lambert * (0.35 + 0.65 * z)),
      )

      if (esTierra) {
        const indice = Math.min(
          LAND_GLYPHS.length - 1,
          Math.floor(luz * LAND_GLYPHS.length),
        )
        lineaTierra += LAND_GLYPHS[indice] ?? '+'
        lineaOceano += ' '
      } else {
        const indice = luz > 0.5 ? 1 : 0
        lineaTierra += ' '
        lineaOceano += OCEAN_GLYPHS[indice] ?? ' '
      }
    }

    filasTierra.push(lineaTierra)
    filasOceano.push(lineaOceano)
  }

  return {
    ocean: filasOceano.join('\n'),
    land: filasTierra.join('\n'),
  }
}

/** Longitud visible en grados, normalizada a 0–360. */
export function rotationDegrees(rotation: number): number {
  return normalizarGrados((rotation * 180) / Math.PI)
}
