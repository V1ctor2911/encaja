export default function MatchScore({ score }) {
  if (score == null) return <span className="muted small">Sin datos suficientes</span>

  return (
    <span className="match-score" aria-label={`${score.toLocaleString('es-ES')} % de encaje por similitud textual`} role="img">
      <svg viewBox="0 0 80 80" aria-hidden="true">
        <circle className="match-score__track" cx="40" cy="40" r="37" />
        {score > 0 && <circle cx="40" cy="40" r="37" pathLength="100" strokeDasharray={`${score} 100`} />}
      </svg>
      <strong>{score.toLocaleString('es-ES')}%</strong>
      <span>Encaje</span>
    </span>
  )
}
