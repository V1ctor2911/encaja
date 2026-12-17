import { useEffect, useState } from 'react'
import { BriefcaseBusiness, FileUser, LogOut } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { health } from '../api/offers'
import { useAuth } from '../context/AuthContext'
import { readSearch, saveSearch } from '../search'
import Brand from './Brand'
import ErrorMessage from './ErrorMessage'
import Spinner from './Spinner'
import './Layout.css'

const PASOS = [
  { to: '/subir-cv', label: 'CV y búsqueda', icon: FileUser },
  { to: '/ofertas', label: 'Ofertas', icon: BriefcaseBusiness },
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
        <div className="topbar__inner">
          <Brand />
          <nav aria-label="Pasos del proceso">
            <ul className="steps">
              {PASOS.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink to={to} className="step">
                    <Icon size={19} />{label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="topbar__user">
            <span className="avatar" aria-hidden="true">{user.email.slice(0, 1).toUpperCase()}</span>
            <span className="topbar__email" title={user.email}>{user.email}</span>
            <button type="button" className="icon-btn" onClick={() => logout()} aria-label="Cerrar sesión" title="Cerrar sesión">
              <LogOut />
            </button>
          </div>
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
