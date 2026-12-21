import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import Suggestions, { DemandSummary } from './Suggestions'

const demand = {
  total_ofertas: 10,
  competencias: [
    { termino: 'AWS', ofertas: 7 },
    { termino: 'Kubernetes', ofertas: 2 },
    { termino: 'Rust', ofertas: 1 },
  ],
}

describe('Suggestions', () => {
  it('ordena lo que falta por demanda y muestra cuántas ofertas lo piden', () => {
    const html = renderToStaticMarkup(
      <Suggestions
        demand={demand}
        items={[{ tipo: 'falta', terminos: ['Kubernetes', 'AWS'], mensaje: 'La oferta menciona…' }]}
      />,
    )
    expect(html.indexOf('AWS')).toBeLessThan(html.indexOf('Kubernetes'))
    expect(html).toContain('7 de 10 ofertas')
    expect(html).toContain('La oferta menciona…')
  })

  it('no muestra nada sin sugerencias', () => {
    expect(renderToStaticMarkup(<Suggestions items={[]} demand={demand} />)).toBe('')
  })
})

describe('DemandSummary', () => {
  it('omite lo que solo aparece en una oferta', () => {
    const html = renderToStaticMarkup(<DemandSummary demand={demand} />)
    expect(html).toContain('AWS')
    expect(html).toContain('Kubernetes')
    expect(html).not.toContain('Rust')
  })

  it('tolera búsquedas guardadas sin resumen', () => {
    expect(renderToStaticMarkup(<DemandSummary demand={undefined} />)).toBe('')
  })
})
