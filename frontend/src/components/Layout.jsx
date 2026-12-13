import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const PASOS = [
  { to: '/subir-cv', label: '1. Subir CV' },
  { to: '/ofertas', label: '2. Ofertas' },
]

export default function Layout() {
  const { user, logout } = useAuth()

  return (
    <div className="app">
      <a href="#contenido" className="skip-link">
        Saltar al contenido
      </a>
      <header className="topbar">
        <span className="brand">Encaja</span>
        <nav aria-label="Pasos del proceso">
          <ul className="steps">
            {PASOS.map((paso) => (
              <li key={paso.to}>
                <NavLink to={paso.to} className={({ isActive }) => (isActive ? 'step step--active' : 'step')}>
                  {paso.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="topbar__user">
          <span>{user?.email}</span>
          <button type="button" className="btn btn--ghost" onClick={() => logout()}>
            Cerrar sesión
          </button>
        </div>
      </header>
      <main id="contenido" className="page" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  )
}
