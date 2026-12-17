import { useRef, useState } from 'react'
import { ArrowRight, BriefcaseBusiness, ChevronRight, CircleHelp, Eye, EyeOff, FileUp, FilePenLine, LockKeyhole, Mail, MapPin, Send, X } from 'lucide-react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import Brand from '../components/Brand'
import ErrorMessage from '../components/ErrorMessage'
import MatchScore from '../components/MatchScore'
import { useAuth } from '../context/AuthContext'
import './Login.css'

const PROCESO = [
  [FileUp, 'Sube tu CV en PDF', 'Revisa las habilidades, la experiencia y la formación que hemos detectado.'],
  [BriefcaseBusiness, 'Compara ofertas', 'Ordenamos las ofertas por similitud con tu CV y señalamos los términos que faltan en el texto.'],
  [FilePenLine, 'Adapta tu CV', 'Compara el borrador con el original y revisa el motivo de cada cambio.'],
  [Send, 'Completa tu candidatura', 'Descarga el CV revisado y abre la oferta original para inscribirte en el portal.'],
]

function SampleOffer() {
  return (
    <>
      <span className="sample-offer__icon"><BriefcaseBusiness size={26} /></span>
      <span className="sample-offer__details">
        <span className="sample-offer__label">Oferta de ejemplo</span>
        <strong>Desarrollador Backend</strong>
        <span><MapPin size={14} /> Madrid <span aria-hidden="true">·</span> Híbrido</span>
      </span>
      <MatchScore score={78} />
    </>
  )
}

function Guide({ dialogRef }) {
  return (
    <dialog className="card guide" ref={dialogRef} aria-labelledby="guia-titulo">
      <header className="card__header">
        <h2 id="guia-titulo">¿Cómo funciona Encaja?</h2>
        <form method="dialog">
          <button type="submit" className="icon-btn" aria-label="Cerrar"><X /></button>
        </form>
      </header>
      <ol className="process">
        {PROCESO.map(([Icon, titulo, texto]) => (
          <li key={titulo}>
            <Icon />
            <div>
              <strong>{titulo}</strong>
              <p className="muted small">{texto}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="sample-offer"><SampleOffer /></div>
      <p className="small">En este ejemplo ficticio, Python, Flask y SQL aparecen en el CV. Docker solo aparece en la oferta.</p>
      <p className="small muted">El encaje mide la similitud entre los textos. No predice la probabilidad de contratación.</p>
    </dialog>
  )
}

export default function Login() {
  const { user, login, register, sessionMessage } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [modo, setModo] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [mostrarClave, setMostrarClave] = useState(false)
  const guia = useRef(null)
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
    setMostrarClave(false)
    setError(null)
  }

  return (
    <main className="access">
      <section className="access__intro" aria-labelledby="intro-titulo">
        <Brand />
        <div className="access__pitch">
          <h1 id="intro-titulo">Encuentra el trabajo<br />que <span>encaja contigo.</span></h1>
          <p>Sube tu CV, descubre ofertas afines a tu perfil y adapta tu candidatura a cada puesto.</p>
        </div>
        <div className="access__flight" aria-hidden="true" />
        <button type="button" className="sample-offer" onClick={() => guia.current.showModal()} aria-haspopup="dialog">
          <SampleOffer />
          <ChevronRight className="sample-offer__arrow" size={20} />
        </button>
      </section>

      <section className="access__form" aria-labelledby="form-titulo">
        <header>
          <h2 id="form-titulo">{esRegistro ? 'Crea tu cuenta' : '¡Hola de nuevo!'}</h2>
          <p className="muted">{esRegistro ? 'Empieza a buscar ofertas con tu CV.' : 'Inicia sesión para continuar con tu búsqueda.'}</p>
        </header>
        <div className="tabs" role="group" aria-label="Tipo de acceso">
          <button type="button" aria-pressed={!esRegistro} onClick={() => cambiarModo('login')} disabled={enviando}>
            Iniciar sesión
          </button>
          <button type="button" aria-pressed={esRegistro} onClick={() => cambiarModo('register')} disabled={enviando}>
            Crear cuenta
          </button>
        </div>
        {sessionMessage && (
          <p className="alert alert--info" role="status">
            {sessionMessage}
          </p>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <div>
            <label htmlFor="email">Correo electrónico</label>
            <div className="input-icon">
              <Mail />
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="tu@correo.com"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label htmlFor="password">Contraseña</label>
            <div className="input-icon">
              <LockKeyhole />
              <input
                id="password"
                type={mostrarClave ? 'text' : 'password'}
                autoComplete={esRegistro ? 'new-password' : 'current-password'}
                placeholder={esRegistro ? 'Crea una contraseña' : 'Introduce tu contraseña'}
                required
                minLength={8}
                aria-describedby={esRegistro ? 'password-ayuda' : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button" className="icon-btn"
                onClick={() => setMostrarClave(!mostrarClave)}
                aria-label={mostrarClave ? 'Ocultar contraseña' : 'Mostrar contraseña'}
              >
                {mostrarClave ? <EyeOff /> : <Eye />}
              </button>
            </div>
            {esRegistro && <p id="password-ayuda" className="muted small">Mínimo 8 caracteres.</p>}
          </div>

          <ErrorMessage error={error} />

          <button type="submit" className="btn btn--primary" disabled={enviando} aria-busy={enviando}>
            {enviando ? 'Un momento…' : esRegistro ? 'Crear cuenta' : 'Entrar'}
            {!enviando && <ArrowRight />}
          </button>
        </form>
        <button type="button" className="guide-link" onClick={() => guia.current.showModal()} aria-haspopup="dialog">
          <CircleHelp size={17} /> ¿Cómo funciona Encaja?
        </button>
      </section>
      <Guide dialogRef={guia} />
    </main>
  )
}
