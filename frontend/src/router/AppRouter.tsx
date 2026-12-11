import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { lazy, Suspense } from 'react'

import ProtectedRoute from '@/components/layout/ProtectedRoute'
import Health from '@/pages/Health'
import Landing from '@/pages/Landing'
import Login from '@/pages/Login'
import Register from '@/pages/Register'

/**
 * Rutas de la aplicacion.
 *
 * Se usa `createBrowserRouter` (data router de React Router 7) porque
 * permite definir guardas de forma declarativa y anidar layouts: las rutas
 * privadas cuelgan de `ProtectedRoute`, que exige una sesion valida.
 *
 * Las paginas pesadas se cargan de forma diferida: arrastran librerias que
 * solo hacen falta cuando se abren (react-markdown ~171 kB, zod).
 */
const AgentChat = lazy(() => import('@/pages/AgentChat'))
const Dashboard = lazy(() => import('@/pages/Dashboard'))
const Destinations = lazy(() => import('@/pages/Destinations'))
const Documents = lazy(() => import('@/pages/Documents'))
const Profile = lazy(() => import('@/pages/Profile'))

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
    element: <Landing />,
  },
  {
    path: '/health',
    element: <Health />,
  },
  {
    path: '/login',
    element: <Login />,
  },
  {
    path: '/register',
    element: <Register />,
  },
  {
    // Rutas privadas: exigen sesion valida.
    element: <ProtectedRoute />,
    children: [
      {
        path: '/dashboard',
        element: (
          <Suspense fallback={<PageFallback />}>
            <Dashboard />
          </Suspense>
        ),
      },
      {
        path: '/destinos',
        element: (
          <Suspense fallback={<PageFallback />}>
            <Destinations />
          </Suspense>
        ),
      },
      {
        path: '/documentos',
        element: (
          <Suspense fallback={<PageFallback />}>
            <Documents />
          </Suspense>
        ),
      },
      {
        path: '/chat',
        element: (
          <Suspense fallback={<PageFallback />}>
            <AgentChat />
          </Suspense>
        ),
      },
      {
        path: '/perfil',
        element: (
          <Suspense fallback={<PageFallback />}>
            <Profile />
          </Suspense>
        ),
      },
    ],
  },
])

export default function AppRouter() {
  return <RouterProvider router={router} />
}
