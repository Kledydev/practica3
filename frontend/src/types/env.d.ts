/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** URL base del backend FastAPI. Solo el backend tiene claves de IA. */
  readonly VITE_API_URL: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
