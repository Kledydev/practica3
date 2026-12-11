import { fileURLToPath, URL } from 'node:url'

import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
  build: {
    outDir: 'dist',
    sourcemap: true,
    // El bundle principal son React 19, React Router, TanStack Query,
    // zustand y axios: 500 kB en crudo, 157 kB con gzip. Es el nucleo del
    // framework, que todas las paginas necesitan, asi que partirlo no
    // ahorraria nada al usuario. Las paginas pesadas ya van en chunks
    // aparte (react-markdown, ~169 kB).
    chunkSizeWarningLimit: 600,
  },
})
