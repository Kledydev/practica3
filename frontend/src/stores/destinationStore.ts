import { create } from 'zustand'

import type { Destination } from '@/types/api'

interface DestinationState {
  destination: Destination
  setDestination: (destination: Destination) => void
  setCountry: (countryCode: string, country: string) => void
  setRegion: (region: string) => void
  setCity: (city: string) => void
  clear: () => void
}

const EMPTY: Destination = {
  country_code: null,
  country: null,
  region: null,
  city: null,
}

/**
 * Destino geografico activo.
 *
 * Se guarda por usuario: al cambiar de cuenta se limpia, para no arrastrar
 * el destino de una sesion a otra.
 */
export const useDestinationStore = create<DestinationState>((set) => ({
  destination: EMPTY,

  setDestination: (destination) => set({ destination }),

  setCountry: (countryCode, country) =>
    set({
      destination: {
        country_code: countryCode,
        country,
        region: null,
        city: null,
      },
    }),

  setRegion: (region) =>
    set((estado) => ({
      destination: { ...estado.destination, region },
    })),

  setCity: (city) =>
    set((estado) => ({
      destination: { ...estado.destination, city },
    })),

  clear: () => set({ destination: EMPTY }),
}))
