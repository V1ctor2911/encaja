import { useEffect, useId, useRef, useState } from 'react'
import { Link, useNavigate, useOutletContext } from 'react-router-dom'
import * as cvApi from '../api/cv'
import * as offersApi from '../api/offers'
import ErrorMessage from '../components/ErrorMessage'
import Spinner from '../components/Spinner'

const MODALIDADES = [
  { value: 'cualquiera', label: 'Cualquiera' },
  { value: 'remoto', label: 'Remoto' },
  { value: 'hibrido', label: 'Híbrido' },
  { value: 'presencial', label: 'Presencial' },
]

const PORTALES = [
  { id: 'adzuna', label: 'Adzuna' },
  { id: 'infojobs', label: 'InfoJobs' },
  { id: 'himalayas', label: 'Himalayas' },
]

export default function SubirCV() {
  const navigate = useNavigate()
  const { search, setSearch, config } = useOutletContext()
  const { sources: available, demo_mode: demoEnabled } = config
  const filters = search?.params
  const previous = filters?.sources?.filter((id) => available.includes(id))
  const selected = previous?.length ? previous : available
  const fileInputRef = useRef(null)
  const dropTitleId = useId()
  const textPanelId = useId()

  const [cv, setCv] = useState(null)
  const [loadingInitial, setLoadingInitial] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [dragging, setDragging] = useState(false)
  const [showFullText, setShowFullText] = useState(false)

  const [puesto, setPuesto] = useState(filters?.puesto ?? '')
  const [ubicacion, setUbicacion] = useState(filters?.ubicacion ?? '')
  const [modalidad, setModalidad] = useState(filters?.modalidad ?? 'cualquiera')
  const [sources, setSources] = useState(selected)
  const [simulatedFailures, setSimulatedFailures] = useState(filters?.simulate_failure ?? [])

  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState(null)

  useEffect(() => {
    let active = true
    cvApi.list()
      .then((cvData) => { if (active) setCv(cvData.cvs[0] ?? null) })
      .catch((err) => { if (active) setUploadError(err) })
      .finally(() => {
        if (active) setLoadingInitial(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function processFile(file) {
    if (!file || uploading || searching) return
    setUploadError(null)
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setUploadError('Solo se admiten archivos PDF (.pdf).')
      return
    }
    setUploading(true)
    try {
      const resp = await cvApi.upload(file)
      setCv(resp.cv)
      setShowFullText(false)
      setSearch(null)
    } catch (err) {
      setUploadError(err)
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer?.files?.[0]
    processFile(file)
  }

  function toggleSource(sourceId) {
    const next = sources.includes(sourceId)
      ? sources.filter((item) => item !== sourceId)
      : [...sources, sourceId]
    setSources(next)
  }

  function toggleSimulatedFailure(sourceId) {
    setSimulatedFailures((prev) =>
      prev.includes(sourceId) ? prev.filter((item) => item !== sourceId) : [...prev, sourceId],
    )
  }

  const remoteOnly = sources.length === 1 && sources[0] === 'himalayas'

  async function executeSearch() {
    setSearchError(null)
    if (!cv) {
      setSearchError('Primero sube tu CV en PDF para poder calcular el encaje.')
      return
    }
    if (!puesto.trim()) {
      setSearchError('Indica el puesto que deseas buscar.')
      return
    }
    if (sources.length === 0) {
      setSearchError('Selecciona al menos un portal de búsqueda.')
      return
    }

    const payload = {
      cv_id: cv.id,
      puesto: puesto.trim(),
      ubicacion: remoteOnly ? '' : ubicacion.trim(),
      modalidad: remoteOnly ? 'remoto' : modalidad,
      sources,
      ...(demoEnabled && simulatedFailures.length > 0 ? { simulate_failure: simulatedFailures } : {}),
    }

    setSearching(true)
    try {
      const result = await offersApi.search(payload)
      setSearch({ params: payload, result })
      navigate('/ofertas')
    } catch (err) {
      setSearchError(err)
    } finally {
      setSearching(false)
    }
  }

  function handleSearchSubmit(e) {
    e.preventDefault()
    executeSearch()
  }

  if (loadingInitial) {
    return <Spinner label="Cargando tu espacio de trabajo…" />
  }

  const sections = cv?.sections ?? {}
  const habilidades = sections.habilidades ?? []
  const experiencia = sections.experiencia ?? []
  const formacion = sections.formacion ?? []

  return (
    <div className="stack">
      <section className="card" aria-labelledby="subir-titulo">
        <div className="card__header">
          <div>
            <h1 id="subir-titulo">1. Sube tu CV en PDF</h1>
            <p className="muted">
              Extraemos el texto seleccionable y detectamos habilidades, experiencia y formación para calcular el encaje.
            </p>
          </div>
          {cv && (
            <span className="pill" aria-label={`CV activo ${cv.filename}, versión ${cv.version}`}>
              {cv.filename} · v{cv.version}
            </span>
          )}
        </div>

        <div
          className={`dropzone ${dragging ? 'dropzone--active' : ''}`}
          role="region"
          aria-labelledby={dropTitleId}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <p id={dropTitleId} className="dropzone__title">
            Arrastra aquí tu currículum en PDF o selecciónalo desde tu equipo
          </p>
          <p className="muted small">
            Solo PDF con texto seleccionable (no escaneados como imagen).
          </p>
          <input
            ref={fileInputRef}
            id="cv-file"
            type="file"
            accept=".pdf,application/pdf"
            className="sr-only"
            onChange={(e) => processFile(e.target.files?.[0])}
          />
          <button
            type="button"
            className="btn btn--secondary"
            disabled={uploading || searching}
            onClick={() => fileInputRef.current?.click()}
          >
            {uploading ? 'Procesando PDF…' : cv ? 'Subir nueva versión (PDF)' : 'Seleccionar PDF'}
          </button>
        </div>

        {uploading && <Spinner label="Leyendo el PDF y detectando secciones…" />}
        <ErrorMessage error={uploadError} />

        {cv && (
          <div className="cv-summary">
            <div className="cv-sections">
              <div className="cv-section">
                <h2>Habilidades detectadas</h2>
                {habilidades.length > 0 ? (
                  <ul className="tag-list" aria-label="Habilidades detectadas">
                    {habilidades.map((skill) => (
                      <li key={skill} className="tag">
                        {skill}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted small">No se detectaron habilidades específicas en el texto.</p>
                )}
              </div>

              <div className="cv-section">
                <h2>Experiencia detectada</h2>
                {experiencia.length > 0 ? (
                  <ul className="plain-list">
                    {experiencia.map((item, idx) => (
                      <li key={`${idx}-${item.slice(0, 20)}`}>{item}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted small">No se detectó una sección de experiencia con ese encabezado.</p>
                )}
              </div>

              <div className="cv-section">
                <h2>Formación detectada</h2>
                {formacion.length > 0 ? (
                  <ul className="plain-list">
                    {formacion.map((item, idx) => (
                      <li key={`${idx}-${item.slice(0, 20)}`}>{item}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted small">No se detectó una sección de formación con ese encabezado.</p>
                )}
              </div>
            </div>

            <div className="cv-text-toggle">
              <button
                type="button"
                className="btn btn--ghost"
                aria-expanded={showFullText}
                aria-controls={textPanelId}
                onClick={() => setShowFullText((v) => !v)}
              >
                {showFullText ? 'Ocultar texto extraído' : 'Comprobar texto extraído'}
              </button>
              <span className="muted small">{cv.text.length} caracteres extraídos</span>
            </div>

            {showFullText && (
              <div id={textPanelId} className="extracted-text" role="region" aria-label="Texto extraído del PDF">
                <pre>{cv.text}</pre>
              </div>
            )}
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="filtros-titulo">
        <div className="card__header">
          <div>
            <h2 id="filtros-titulo">2. Filtros de búsqueda</h2>
            <p className="muted">
              Enviamos solo los filtros necesarios a los portales seleccionados y ordenamos los resultados por similitud textual con tu CV.
            </p>
          </div>
          {demoEnabled && <span className="badge">Modo demostración · datos ficticios</span>}
        </div>

        <form onSubmit={handleSearchSubmit} noValidate>
          <div className="form-grid">
            <div>
              <label htmlFor="filtro-puesto">Puesto o palabras clave</label>
              <input
                id="filtro-puesto"
                type="text"
                required
                placeholder="Ej. Desarrollador Python, Backend Flask"
                value={puesto}
                onChange={(e) => setPuesto(e.target.value)}
              />
            </div>

            <div>
              <label htmlFor="filtro-ubicacion">Ubicación (opcional)</label>
              <input
                id="filtro-ubicacion"
                type="text"
                placeholder="Ej. Madrid, Barcelona"
                value={remoteOnly ? 'España' : ubicacion}
                disabled={remoteOnly}
                onChange={(e) => setUbicacion(e.target.value)}
              />
            </div>

            <div>
              <label htmlFor="filtro-modalidad">Modalidad</label>
              <select
                id="filtro-modalidad"
                value={remoteOnly ? 'remoto' : modalidad}
                disabled={remoteOnly}
                onChange={(e) => setModalidad(e.target.value)}
              >
                {MODALIDADES.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <fieldset className="fieldset">
            <legend>Portales de búsqueda</legend>
            <div className="checkbox-row">
              {PORTALES.filter((portal) => available.includes(portal.id)).map((portal) => (
                <label key={portal.id} className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={sources.includes(portal.id)}
                    onChange={() => toggleSource(portal.id)}
                  />
                  <span>{portal.label}</span>
                </label>
              ))}
            </div>
            {sources.includes('himalayas') && (
              <p className="muted small">
                Himalayas muestra empleos remotos abiertos a residentes en España. La ciudad solo se aplica a los demás portales.
              </p>
            )}
            {available.length === 1 && available[0] === 'himalayas' && (
              <p className="muted small">Para buscar también puestos presenciales o híbridos, configura Adzuna o InfoJobs en el servidor.</p>
            )}
          </fieldset>

          {demoEnabled && (
            <div className="demo-panel">
              <fieldset className="fieldset fieldset--subtle">
                <legend>Simulación de fallos (modo demostración)</legend>
                <div className="checkbox-row">
                  {PORTALES.filter((portal) => available.includes(portal.id)).map((portal) => (
                    <label key={portal.id} className="checkbox-label">
                      <input
                        type="checkbox"
                        checked={simulatedFailures.includes(portal.id)}
                        onChange={() => toggleSimulatedFailure(portal.id)}
                      />
                      <span>Simular fallo de {portal.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </div>
          )}

          <ErrorMessage error={searchError} />

          <button type="submit" className="btn btn--primary" disabled={searching || uploading} aria-busy={searching}>
            {searching ? 'Buscando y clasificando ofertas…' : 'Buscar ofertas'}
          </button>
        </form>
      </section>

      {searching && <Spinner label="Consultando portales y calculando puntuaciones TF-IDF…" />}

      {search && !searching && (
        <Link to="/ofertas">Volver a los resultados de «{search.params.puesto}»</Link>
      )}
    </div>
  )
}
