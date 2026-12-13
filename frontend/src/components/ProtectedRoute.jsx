import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Spinner from './Spinner'

// Envuelve las rutas que requieren sesión. Sin usuario, redirige al acceso
// recordando a dónde quería ir.
export default function ProtectedRoute() {
  const { user, checking } = useAuth()
  const location = useLocation()

  if (checking) return <Spinner label="Recuperando tu sesión…" />
  if (!user) return <Navigate to="/acceso" replace state={{ from: location }} />
  return <Outlet />
}
