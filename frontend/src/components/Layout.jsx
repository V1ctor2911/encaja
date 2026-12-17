import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { health } from '../api/offers'
import { useAuth } from '../context/AuthContext'
import { readSearch, saveSearch } from '../search'
import ErrorMessage from './ErrorMessage'
import Spinner from './Spinner'

const PASOS = [
  { to: '/subir-cv', label: '1. Subir CV' },
  { to: '/ofertas', label: '2. Ofertas' },
]

export default function Layout() {
  const { user, logout } = useAuth()
  const { pathname } = useLocation()
  const [search, setSearch] = useState(null)
  const [config, setConfig] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true
    health().then((data) => {
      if (!active) return
      setSearch(readSearch(user.id, data.demo_mode))
      setConfig(data)
    }).catch((err) => { if (active) setError(err) })
    return () => { active = false }
  }, [user.id])

  useEffect(() => {
    if (config) saveSearch(user.id, search)
  }, [user.id, search, config])

  useEffect(() => {
    document.getElementById('contenido')?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [pathname])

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
        {error ? (
          <>
            <ErrorMessage error={error} />
            <button type="button" className="btn btn--secondary" onClick={() => window.location.reload()}>Reintentar</button>
          </>
        ) : config ? (
          <Outlet context={{ search, setSearch, config }} />
        ) : <Spinner label="Consultando portales configurados…" />}
      </main>
    </div>
  )
}
