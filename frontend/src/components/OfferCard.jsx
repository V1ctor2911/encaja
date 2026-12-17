const MODALIDADES = {
  remoto: 'Remoto',
  hibrido: 'Híbrido',
  presencial: 'Presencial',
  desconocida: 'Modalidad desconocida',
}

export const PORTALES = { adzuna: 'Adzuna', infojobs: 'InfoJobs', himalayas: 'Himalayas', demo: 'Demostración' }

function Terms({ label, terms, match }) {
  return (
    <div className="term-row">
      <span className="small muted">{label}</span>
      {terms.length === 0 && <span className="small muted">Sin términos destacados</span>}
      {terms.map((term) => (
        <span key={term} className={match ? 'tag tag--match' : 'tag tag--missing'}>{term}</span>
      ))}
    </div>
  )
}

export default function OfferCard({ offer, children }) {
  return (
    <article className="offer-card" aria-labelledby={`oferta-${offer.id}`}>
      <div className="offer-card__top">
        <div>
          <div className="offer-card__badges">
            {offer.source === 'himalayas' ? (
              <a className="pill" href="https://himalayas.app" rel="noopener noreferrer" target="_blank">Himalayas</a>
            ) : (
              <span className="pill">{PORTALES[offer.portal] ?? offer.source}</span>
            )}
            <span className="pill pill--muted">{MODALIDADES[offer.modality] ?? offer.modality}</span>
            {offer.is_demo && <span className="badge">Datos ficticios</span>}
          </div>
          <h2 id={`oferta-${offer.id}`}>{offer.title}</h2>
          <p className="muted">
            {[offer.company, offer.location].filter(Boolean).join(' · ') || 'Empresa y ubicación sin especificar'}
          </p>
        </div>
        <div className="offer-card__score">
          {offer.score === null ? (
            <strong>Sin datos suficientes</strong>
          ) : (
            <>
              <strong>{offer.score.toLocaleString('es-ES')} %</strong>
              <span>similitud textual</span>
            </>
          )}
        </div>
      </div>
      {offer.description.length > 420 ? (
        <details className="offer-card__desc">
          <summary><span>{offer.description.slice(0, 320)}… </span><strong>Descripción completa</strong></summary>
          <p>{offer.description}</p>
        </details>
      ) : (
        <p className="offer-card__desc">{offer.description}</p>
      )}
      <div className="offer-card__terms">
        <Terms label="Coincidencias" terms={offer.matched_terms} match />
        <Terms label="Términos no detectados en el CV" terms={offer.missing_terms} />
      </div>
      {children}
    </article>
  )
}
