import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode, useEffect } from 'react'
import { createRoot } from 'react-dom/client'

import AppRouter from '@/router/AppRouter'
import { API_URL } from '@/services/apiClient'
import { useAuthStore } from '@/stores/authStore'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

/**
 * Revalida la sesion guardada al cargar la aplicacion.
 *
 * El token vive en localStorage, asi que puede haber caducado o haber sido
 * revocado. Preguntar al backend es lo unico fiable: sin esta llamada, la
 * aplicacion creeria que el usuario sigue dentro y las rutas privadas
 * fallarian mas tarde con un error confuso.
 */
function SessionBootstrap({ children }: { children: React.ReactNode }) {
  const restore = useAuthStore((estado) => estado.restore)

  useEffect(() => {
    void restore()
  }, [restore])

  // Despierta el backend en Render Free, que se duerme tras 15 minutos sin
  // trafico. Es un GET ligero a la raiz (sin IA ni base de datos) y falla en
  // silencio: no debe bloquear ni ensuciar la interfaz.
  useEffect(() => {
    const controller = new AbortController()
    void fetch(`${API_URL}/`, { signal: controller.signal }).catch(() => undefined)
    return () => controller.abort()
  }, [])

  return <>{children}</>
}

const container = document.getElementById('root')
if (!container) {
  throw new Error('No se encontro el elemento #root en index.html')
}

createRoot(container).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <SessionBootstrap>
        <AppRouter />
      </SessionBootstrap>
    </QueryClientProvider>
  </StrictMode>,
)
