import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { lazy, Suspense } from 'react'

import App from '@/App'
import Health from '@/pages/Health'

/**
 * Rutas de la aplicacion.
 *
 * Se usa `createBrowserRouter` (data router de React Router 7) porque
 * permite definir guardas de forma declarativa y anidar layouts.
 * Las rutas protegidas llegan en la FASE 9, con la autenticacion.
 *
 * La pagina del agente se carga de forma diferida: arrastra
 * `react-markdown` (~170 kB) y solo hace falta cuando se abre esa vista.
 */
const AgentChat = lazy(() => import('@/pages/AgentChat'))

function PageFallback() {
  return (
    <div className="bg-hero-gradient flex min-h-screen items-center justify-center">
      <p className="text-globe-700">Cargando...</p>
    </div>
  )
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
  },
  {
    path: '/health',
    element: <Health />,
  },
  {
    path: '/agent',
    element: (
      <Suspense fallback={<PageFallback />}>
        <AgentChat />
      </Suspense>
    ),
  },
])

export default function AppRouter() {
  return <RouterProvider router={router} />
}
