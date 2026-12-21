import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, BriefcaseBusiness, Download, FilePenLine, Info, RotateCw, SearchX } from 'lucide-react'
import { Link, useOutletContext, useParams } from 'react-router-dom'
import * as applications from '../api/applications'
import * as cvApi from '../api/cv'
import CvComparison from '../components/CvComparison'
import ErrorMessage from '../components/ErrorMessage'
import OfferCard from '../components/OfferCard'
import Spinner from '../components/Spinner'
import Suggestions from '../components/Suggestions'
import { offerUrl, savePdf } from '../download'
import './DetalleOferta.css'

export default function DetalleOferta() {
  const { search, config } = useOutletContext()
  const { offerId } = useParams()
  const offer = search?.result.offers.find((item) => String(item.id) === offerId)
  if (!offer || (offer.expires_at && offer.expires_at * 1000 <= Date.now())) {
    return (
      <section className="card empty-state">
        <SearchX />
        <h1>Oferta no disponible</h1>
        <p>La oferta ha caducado o ya no figura en tu última búsqueda.</p>
        <Link className="btn btn--primary" to="/ofertas"><ArrowLeft /> Volver a ofertas</Link>
      </section>
    )
  }
  const cvId = search.result.cv_id
  return (
    <Review
      key={`${cvId}-${offer.id}`}
      cvId={cvId}
      offer={offer}
      gemini={config.gemini_configured}
      demand={search.result.missing_summary}
    />
  )
}

function Review({ cvId, offer, gemini, demand }) {
  const [cv, setCv] = useState(null)
  const [application, setApplication] = useState(null)
  const [consent, setConsent] = useState(false)
  const [method, setMethod] = useState(gemini ? 'gemini' : 'local')
  const [reviewed, setReviewed] = useState(false)
  const [busy, setBusy] = useState('loading')
  const [error, setError] = useState(null)
  const [downloaded, setDownloaded] = useState(false)
  const [blocked, setBlocked] = useState(false)
  const demoOffer = useRef(null)
  const proposal = useRef(null)
  const url = offerUrl(offer)

  useEffect(() => {
    let active = true
    cvApi.get(cvId)
      .then(({ cv }) => { if (active) setCv(cv) })
      .catch((err) => { if (active) setError(err) })
      .finally(() => { if (active) setBusy('') })
    return () => { active = false }
  }, [cvId])

  useEffect(() => {
    if (application) {
      proposal.current?.focus({ preventScroll: true })
      proposal.current?.scrollIntoView({ block: 'start' })
    }
  }, [application])

  async function prepare() {
    setBusy('preparing')
    setError(null)
    setDownloaded(false)
    setReviewed(false)
    setApplication(null)
    try {
      const data = await applications.prepare(offer.id, cv.id, method, consent)
      setApplication({ ...data.application, warnings: data.warnings, suggestions: data.suggestions ?? [] })
    } catch (err) {
      setError(err)
    } finally {
      setBusy('')
    }
  }

  async function finish() {
    if (!reviewed || busy) return
    setError(null)
    setDownloaded(false)
    setBusy('downloading')
    // Reserva la pestaña durante el clic y navega solo si se obtuvo el PDF.
    const tab = url ? window.open('', '_blank') : null
    if (tab) tab.opener = null
    try {
      const { id, draft_version } = application
      await applications.review(id, draft_version, reviewed)
      const pdf = await applications.download(id, draft_version)
      savePdf(pdf)
      setDownloaded(true)
      setBlocked(Boolean(url && (!tab || tab.closed)))
      if (tab && !tab.closed) tab.location.replace(url)
      if (offer.is_demo) demoOffer.current.showModal()
    } catch (err) {
      tab?.close()
      setError(err)
      if (err.code === 'version_desactualizada') {
        setReviewed(false)
        setApplication(null)
      }
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="stack">
      <header className="review-header">
        <Link to="/ofertas"><ArrowLeft size={18} /> Volver a ofertas</Link>
        <h1>Revisa tu CV para esta oferta</h1>
      </header>
      <OfferCard offer={offer} />
      {offer.score != null && (
        <p className="score-note small muted"><Info size={17} /> El encaje compara la oferta con tu CV original. Se mantiene al generar el borrador y no predice tus opciones de contratación.</p>
      )}
      {cv && (
        <section className="card prepare">
          <h2 className="section-title"><FilePenLine /> Adaptación del CV</h2>
          {gemini && (
            <fieldset className="fieldset" disabled={!!busy}>
              <legend>Cómo adaptar tu CV</legend>
              <div className="checkbox-row">
                {['gemini', 'local'].map((value) => (
                  <label className="checkbox-label" key={value}>
                    <input type="radio" name="method" checked={method === value} onChange={() => {
                      setMethod(value)
                      setConsent(false)
                      setApplication(null)
                      setReviewed(false)
                      setError(null)
                    }} />
                    {value === 'gemini' ? 'Google Gemini' : 'Análisis local'}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {method === 'local' ? (
            <p>El análisis local destaca las habilidades que pide la oferta, respeta el orden de tu CV y te sugiere qué añadir o qué aprender. El CV se queda en el servidor de Encaja.</p>
          ) : (
            <>
              <p>Gemini redactará el perfil para este puesto, reformulará la experiencia y los proyectos y agrupará las habilidades más relevantes.</p>
              <p className="small muted">Enviaremos a Google Gemini la oferta y secciones de tu CV sin los datos de contacto detectados. Una segunda consulta contrastará las reformulaciones con el original. Revisa los datos antes de compartirlos.</p>
              <p className="small muted">Si Gemini 3.5 Flash Lite está saturado, se reintentará una vez con Gemini 3.1 Flash Lite.</p>
              <label className="checkbox-label">
                <input type="checkbox" checked={consent} disabled={!!busy} onChange={(e) => setConsent(e.target.checked)} />
                Autorizo compartir estos datos con Gemini para adaptar y comprobar el CV
              </label>
            </>
          )}
          <button
            className="btn btn--primary"
            onClick={prepare}
            disabled={!!busy || (method === 'gemini' && !consent)}
          >
            {application ? <><RotateCw /> Generar otro borrador</> : <><FilePenLine /> Adaptar mi CV</>}
          </button>
        </section>
      )}
      {busy === 'loading' && <Spinner label="Recuperando tu CV…" />}
      {busy === 'preparing' && <Spinner label="Preparando la propuesta y comprobando las referencias…" />}
      {!application && <ErrorMessage error={error} />}
      {cv && (
        <div className="stack proposal" tabIndex={-1} ref={proposal}>
          <Suggestions items={application?.suggestions} demand={demand} />
          {application?.warnings?.map((warning) => (
            <p key={warning} role="status" className="alert alert--warning">{warning}</p>
          ))}
          <CvComparison cv={cv} application={application} />
        </div>
      )}
      {application && (
        <section className="card download">
          <h2>Descarga el CV revisado</h2>
          <p>Comprueba las fechas, la experiencia y los datos de contacto. Tú decides si completas la candidatura en el portal.</p>
          <label className="checkbox-label">
            <input type="checkbox" checked={reviewed} disabled={!!busy} onChange={(e) => setReviewed(e.target.checked)} />
            He revisado el CV
          </label>
          {!url && !offer.is_demo && <p className="alert alert--warning">El portal no ha facilitado un enlace válido.</p>}
          <button className="btn btn--primary" disabled={!reviewed || !!busy} onClick={finish}>
            <Download />
            {busy === 'downloading' ? 'Generando el PDF…' : offer.is_demo
              ? 'Descargar CV y abrir oferta de ejemplo'
              : url ? 'Descargar CV y abrir oferta' : 'Descargar CV'}
          </button>
          <ErrorMessage error={error} />
          {downloaded && (
            <p className="alert alert--info" role="status">
              Descarga iniciada. {blocked && 'El navegador ha bloqueado la pestaña. '}
              {url && <a href={url} target="_blank" rel="noopener noreferrer">Abrir la oferta en el portal</a>}
            </p>
          )}
        </section>
      )}
      {offer.is_demo && (
        <dialog ref={demoOffer} className="card demo-offer" aria-labelledby="demo-titulo">
          <span className="badge">Oferta ficticia · demostración</span>
          <h2 className="section-title" id="demo-titulo"><BriefcaseBusiness /> {offer.title}</h2>
          <p>{offer.company} · {offer.location}</p>
          <p>{offer.description}</p>
          <p className="muted">En una oferta real, completarías la candidatura en el portal de empleo.</p>
          <form method="dialog"><button className="btn btn--secondary">Cerrar ejemplo</button></form>
        </dialog>
      )}
    </div>
  )
}
