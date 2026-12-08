import { createBrowserRouter, RouterProvider } from 'react-router-dom'

import App from '@/App'
import Health from '@/pages/Health'

/**
 * Rutas de la aplicacion.
 *
 * Se usa `createBrowserRouter` (data router de React Router 7) porque
 * permite definir guardas de forma declarativa y anidar layouts.
 * Las rutas protegidas llegan en la FASE 9, con la autenticacion.
 */
const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
  },
  {
    path: '/health',
    element: <Health />,
  },
])

export default function AppRouter() {
  return <RouterProvider router={router} />
}
