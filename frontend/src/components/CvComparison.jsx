import { FileCheck2, FileText, Files } from 'lucide-react'

function Document({ title, text, changes, side }) {
  const highlighted = new Set()
  for (const change of changes) {
    for (let i = 0; i < change[`${side}_length`]; i++) {
      highlighted.add(change[`${side}_line`] + i)
    }
  }
  return (
    <section className={`document document--${side}`}>
      <h3>{side === 'draft' ? <FileCheck2 size={19} /> : <FileText size={19} />}{title}</h3>
      <ol>
        {text.split('\n').map((line, index) => (
          <li key={index}>{highlighted.has(index + 1) ? <mark>{line}</mark> : line}</li>
        ))}
      </ol>
    </section>
  )
}

function lineRange(start, length) {
  return length > 1 ? `Líneas ${start}–${start + length - 1}` : `Línea ${start}`
}

function Change({ change }) {
  const { source_line, source_length, draft_line, draft_length, evidence_lines = [] } = change
  const added = source_length === 0
  return (
    <li>
      <strong>
        {added ? 'Perfil nuevo' : lineRange(source_line, source_length)}
        {' → '}{lineRange(draft_line, draft_length)}
      </strong>
      {' · '}{change.description}
      {(added || evidence_lines.some((line) => line !== source_line)) && (
        <div className="small muted">
          {evidence_lines.length > 1 ? 'Secciones de origen en las líneas ' : 'Sección de origen en la línea '}
          {evidence_lines.join(', ')}
        </div>
      )}
    </li>
  )
}

export default function CvComparison({ cv, application }) {
  const changes = application?.changes ?? []
  return (
    <section className="card versions">
      <div className="card__header">
        <h2 className="section-title"><Files /> {application ? 'Compara las versiones' : 'Comprueba el original'}</h2>
        <span className="pill pill--muted">{cv.filename} · v{cv.version}</span>
      </div>
      <div className={application ? 'comparison' : ''}>
        <Document title="CV original" text={cv.text} changes={changes} side="source" />
        {application && (
          <Document
            title={`CV adaptado · v${application.draft_version}`}
            text={application.draft_text}
            changes={changes}
            side="draft"
          />
        )}
      </div>
      {application && (
        <>
          <h3>Cambios propuestos</h3>
          {changes.length ? (
            <ul className="plain-list">
              {changes.map((change) => <Change key={change.draft_line} change={change} />)}
            </ul>
          ) : (
            <p className="muted">Se conserva el texto original. No se han propuesto cambios.</p>
          )}
        </>
      )}
    </section>
  )
}
