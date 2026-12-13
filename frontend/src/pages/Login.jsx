import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import ErrorMessage from '../components/ErrorMessage'
import { useAuth } from '../context/AuthContext'

const PROCESO = [
  ['Sube tu CV en PDF', 'Detectamos habilidades, experiencia y formación. Puedes revisar el texto extraído.'],
  ['Compara ofertas', 'Ordenamos las ofertas por similitud textual con tu CV y mostramos los términos que no aparecen.'],
  ['Revisa la adaptación', 'Proponemos una versión adaptada sin inventar datos y te explicamos cada cambio.'],
  ['Completa la candidatura', 'Descargas el CV revisado y abres la oferta original en el portal.'],
]

export default function Login() {
  const { user, login, register, sessionMessage } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [modo, setModo] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [enviando, setEnviando] = useState(false)

  const destino = location.state?.from?.pathname ?? '/subir-cv'
  if (user) return <Navigate to={destino} replace />

  const esRegistro = modo === 'register'

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setEnviando(true)
    try {
      await (esRegistro ? register(email, password) : login(email, password))
      navigate(destino, { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setEnviando(false)
    }
  }

  function cambiarModo(nuevo) {
    setModo(nuevo)
    setError(null)
  }

  return (
    <div className="access">
      <section className="access__intro" aria-labelledby="intro-titulo">
        <p className="brand brand--light">Encaja</p>
        <h1 id="intro-titulo">Encuentra ofertas que encajan con tu CV</h1>
        <ol className="process">
          {PROCESO.map(([titulo, texto]) => (
            <li key={titulo}>
              <strong>{titulo}</strong>
              <span>{texto}</span>
            </li>
          ))}
        </ol>

        <article className="sample-offer" aria-label="Oferta de ejemplo, datos ficticios">
          <span className="badge">Ejemplo · datos ficticios</span>
          <h2>Desarrollador/a backend Python</h2>
          <p>Empresa Ficticia S.L. · Madrid · Híbrido</p>
          <p className="sample-offer__score">
            <strong>78 %</strong> de encaje
          </p>
          <p className="muted">Coinciden: Python, Flask, SQL · No detectados: Docker</p>
          <p className="muted small">El encaje mide similitud textual, no la probabilidad de contratación.</p>
        </article>
      </section>

      <section className="access__form" aria-labelledby="form-titulo">
        <div className="tabs" role="tablist" aria-label="Tipo de acceso">
          <button
            type="button"
            role="tab"
            aria-selected={!esRegistro}
            className={!esRegistro ? 'tab tab--active' : 'tab'}
            onClick={() => cambiarModo('login')}
          >
            Iniciar sesión
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={esRegistro}
            className={esRegistro ? 'tab tab--active' : 'tab'}
            onClick={() => cambiarModo('register')}
          >
            Crear cuenta
          </button>
        </div>

        <h2 id="form-titulo">{esRegistro ? 'Crea tu cuenta' : 'Bienvenido/a de nuevo'}</h2>
        {sessionMessage && (
          <p className="alert alert--info" role="status">
            {sessionMessage}
          </p>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <label htmlFor="email">Correo electrónico</label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />

          <label htmlFor="password">Contraseña</label>
          <input
            id="password"
            type="password"
            autoComplete={esRegistro ? 'new-password' : 'current-password'}
            required
            minLength={8}
            aria-describedby={esRegistro ? 'password-ayuda' : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {esRegistro && (
            <p id="password-ayuda" className="muted small">
              Mínimo 8 caracteres.
            </p>
          )}

          <ErrorMessage error={error} />

          <button type="submit" className="btn btn--primary" disabled={enviando} aria-busy={enviando}>
            {enviando ? 'Un momento…' : esRegistro ? 'Crear cuenta' : 'Entrar'}
          </button>
        </form>
      </section>
    </div>
  )
}
