import { useParams } from 'react-router-dom'

// Pantalla del integrante 3: revisar la adaptación y «Descargar CV y abrir oferta».
export default function DetalleOferta() {
  const { offerId } = useParams()
  return (
    <section aria-labelledby="detalle-titulo">
      <h1 id="detalle-titulo">Revisar y enviar</h1>
      <p className="muted">Pantalla pendiente (integrante 3). Oferta {offerId}.</p>
    </section>
  )
}
