import { useState } from 'react'
import { ArrowDownWideNarrow, ArrowRight, BriefcaseBusiness, Info, Search, SearchX, SlidersHorizontal, X } from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import { dismiss } from '../api/offers'
import ErrorMessage from '../components/ErrorMessage'
import OfferCard, { PORTALES } from '../components/OfferCard'
import PageHeader from '../components/PageHeader'
import { DemandSummary } from '../components/Suggestions'

export default function Ofertas() {
  const { search, setSearch } = useOutletContext()
  const [pending, setPending] = useState(null)
  const [error, setError] = useState(null)
  const [notice, setNotice] = useState('')

  if (!search) {
    return (
      <section className="card empty-state">
        <BriefcaseBusiness />
        <h1>Tus ofertas</h1>
        <p>Selecciona un CV e indica el puesto que te interesa para ver las ofertas por orden de encaje.</p>
        <Link className="btn btn--primary" to="/subir-cv"><Search /> Preparar una búsqueda</Link>
      </section>
    )
  }
  const { result, params } = search

  async function handleDismiss(offer) {
    setPending(offer.id)
    setError(null)
    setNotice('')
    try {
      await dismiss(offer.id)
      setSearch((current) => {
        if (current !== search) return current
        const offers = result.offers.filter((item) => item.id !== offer.id)
        return { params, result: { ...result, offers, total: offers.length } }
      })
      setNotice(`Has descartado «${offer.title}». Ya no aparecerá en tus búsquedas.`)
    } catch (err) {
      setError(err)
    } finally {
      setPending(null)
    }
  }

  return (
    <section className="stack">
      <PageHeader title={`Ofertas para «${params.puesto}»`}>
        <span>
          {result.total === 1 ? '1 oferta' : `${result.total} ofertas`}
          {params.ubicacion && ` · ${params.ubicacion}`}
        </span>
        {result.demo_mode && <span className="badge">Ofertas ficticias · Adaptación local</span>}
      </PageHeader>
      <div className="results-toolbar">
        {result.offers.length > 0 && (
          <>
            <div className="sort-order"><ArrowDownWideNarrow size={20} /> Mayor encaje primero</div>
            <details className="ranking-info">
              <summary><Info size={17} /> ¿Qué mide el encaje?</summary>
              <p className="muted small">{result.ranking_note}</p>
            </details>
          </>
        )}
        <Link className="btn btn--secondary" to="/subir-cv"><SlidersHorizontal /> Ajustar filtros</Link>
      </div>
      {result.warnings.map((warn) => (
        <p key={warn.source} className="alert alert--warning" role="status">
          <strong>{PORTALES[warn.source] ?? warn.source}</strong> · {warn.message}
        </p>
      ))}
      {result.insufficient_data && (
        <p className="alert alert--warning" role="status">
          {result.insufficient_data_message || 'Sin datos suficientes'} para calcular el encaje.
        </p>
      )}
      <ErrorMessage error={error} />
      {notice && <p role="status" className="alert alert--info">{notice}</p>}
      {result.offers.length > 0 && <DemandSummary demand={result.missing_summary} />}
      {result.offers.length === 0 ? (
        <div className="card empty-state" role="status">
          <SearchX />
          <h2>No hay ofertas con estos filtros</h2>
          <p>Prueba con un puesto más general o amplía la ubicación.</p>
        </div>
      ) : (
        <ol className="offer-list">
          {result.offers.map((offer) => (
            <li key={offer.id}>
              <OfferCard offer={offer}>
                <div className="offer-actions">
                  <Link className="btn btn--primary" to={`/ofertas/${offer.id}`} aria-label={`Ver oferta de ${offer.title}`}>
                    Ver oferta <ArrowRight />
                  </Link>
                  <button
                    className="btn btn--ghost"
                    disabled={pending !== null}
                    onClick={() => handleDismiss(offer)}
                    aria-label={`Descartar ${offer.title}`}
                  >
                    <X /> {pending === offer.id ? 'Descartando…' : 'Descartar'}
                  </button>
                </div>
              </OfferCard>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
