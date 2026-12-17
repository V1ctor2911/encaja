import { Building2, ChevronDown, CircleCheck, CircleDashed, MapPin } from 'lucide-react'
import MatchScore from './MatchScore'
import './OfferCard.css'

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
      <span className="term-label">{match ? <CircleCheck /> : <CircleDashed />}{label}</span>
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
      <div className="offer-card__heading">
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
        <p className="offer-card__meta">
          {offer.company && <span><Building2 size={16} />{offer.company}</span>}
          {offer.location && <span><MapPin size={16} />{offer.location}</span>}
          {!offer.company && !offer.location && 'Empresa y ubicación sin especificar'}
        </p>
      </div>
      {offer.description.length > 420 ? (
        <details className="offer-card__desc">
          <summary>
            <span>{offer.description}</span>
            <strong>Descripción completa <ChevronDown size={16} /></strong>
          </summary>
          <p>{offer.description}</p>
        </details>
      ) : (
        <p className="offer-card__desc">{offer.description}</p>
      )}
      <div className="offer-card__terms">
        <Terms label="Coincidencias" terms={offer.matched_terms} match />
        <Terms label="No detectados en el CV" terms={offer.missing_terms} />
      </div>
      <div className="offer-card__side">
        <div className="offer-card__panel">
          <div className="offer-card__score">
            <MatchScore score={offer.score} />
            {offer.score != null && <span className="score-caption">Similitud textual</span>}
          </div>
          {children}
        </div>
      </div>
    </article>
  )
}
