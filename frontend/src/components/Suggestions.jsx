import { Lightbulb } from 'lucide-react'
import './Suggestions.css'

const TITLES = {
  falta: 'Lo que pide la oferta y no está en tu CV',
  solo_habilidades: 'Demuestra dónde lo has usado',
  perfil: 'Refuerza tu perfil',
}

// Veces que cada competencia aparece en las ofertas de la última búsqueda.
function demandCounts(demand) {
  return new Map((demand?.competencias ?? []).map((item) => [item.termino, item.ofertas]))
}

// Sugerencias para la persona. Encaja nunca las añade al CV por su cuenta.
export default function Suggestions({ items, demand }) {
  if (!items?.length) return null
  const counts = demandCounts(demand)
  const total = demand?.total_ofertas ?? 0

  return (
    <section className="card suggestions" aria-labelledby="sugerencias-titulo">
      <h2 className="section-title" id="sugerencias-titulo"><Lightbulb /> Sugerencias para esta oferta</h2>
      <p className="small muted">Encaja no añade nada a tu CV por su cuenta: tú sabes qué dominas. Úsalas para completar el CV o para decidir qué aprender.</p>
      <ul className="suggestion-list">
        {items.map((item) => {
          // Lo más pedido en la búsqueda primero: es lo que más merece la pena aprender.
          const terms = item.tipo === 'falta'
            ? [...item.terminos].sort((a, b) => (counts.get(b) ?? 0) - (counts.get(a) ?? 0))
            : item.terminos
          return (
            <li key={item.tipo} className={`suggestion suggestion--${item.tipo}`}>
              <h3>{TITLES[item.tipo] ?? 'Sugerencia'}</h3>
              <ul className="tag-list" aria-label="Competencias">
                {terms.map((term) => (
                  <li key={term} className={`tag ${item.tipo === 'falta' ? 'tag--missing' : 'tag--match'}`}>
                    {term}
                    {item.tipo === 'falta' && total > 1 && counts.get(term) > 0 && (
                      <span className="tag__count"> · {counts.get(term)} de {total} ofertas</span>
                    )}
                  </li>
                ))}
              </ul>
              <p>{item.mensaje}</p>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

// Resumen de la búsqueda: lo más pedido que no aparece en el CV.
export function DemandSummary({ demand }) {
  const total = demand?.total_ofertas ?? 0
  // Con varias ofertas, solo lo que se repite: una sola mención dice poco.
  const items = (demand?.competencias ?? []).filter((item) => total < 3 || item.ofertas > 1).slice(0, 6)
  if (!items.length) return null

  return (
    <section className="card demand-summary" aria-labelledby="demanda-titulo">
      <h2 className="section-title" id="demanda-titulo"><Lightbulb /> Lo más pedido en tu búsqueda que no está en tu CV</h2>
      <ul className="tag-list">
        {items.map((item) => (
          <li key={item.termino} className="tag tag--missing">
            {item.termino}<span className="tag__count"> · {item.ofertas} de {total}</span>
          </li>
        ))}
      </ul>
      <p className="small muted">Si ya lo dominas, añádelo a tu CV indicando dónde lo usaste. Si no, son buenas candidatas para aprender.</p>
    </section>
  )
}
