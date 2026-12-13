import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import * as cvApi from '../api/cv'
import * as offersApi from '../api/offers'
import ErrorMessage from '../components/ErrorMessage'
import Spinner from '../components/Spinner'

export const SEARCH_STORAGE_KEY = 'encaja.ultimaBusqueda'

const MODALIDADES = [
  { value: 'cualquiera', label: 'Cualquiera' },
  { value: 'remoto', label: 'Remoto' },
  { value: 'hibrido', label: 'Híbrido' },
  { value: 'presencial', label: 'Presencial' },
]

const PORTALES = [
  { id: 'adzuna', label: 'Adzuna' },
  { id: 'infojobs', label: 'InfoJobs' },
]

const ETIQUETA_MODALIDAD = {
  remoto: 'Remoto',
  hibrido: 'Híbrido',
  presencial: 'Presencial',
  desconocida: 'Modalidad desconocida',
}

const ETIQUETA_PORTAL = {
  adzuna: 'Adzuna',
  infojobs: 'InfoJobs',
  demo: 'Demostración',
}

function leerBusquedaGuardada() {
  try {
    const raw = globalThis.sessionStorage?.getItem(SEARCH_STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function guardarBusqueda(data) {
  try {
    globalThis.sessionStorage?.setItem(SEARCH_STORAGE_KEY, JSON.stringify(data))
  } catch {
    /* almacenamiento no disponible */
  }
}

function limpiarBusqueda() {
  try {
    globalThis.sessionStorage?.removeItem(SEARCH_STORAGE_KEY)
  } catch {
    /* almacenamiento no disponible */
  }
}

export default function SubirCV() {
  const navigate = useNavigate()
  const fileInputRef = useRef(null)
  const dropTitleId = useId()
  const textPanelId = useId()

  const [cv, setCv] = useState(null)
  const [loadingInitial, setLoadingInitial] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [dragging, setDragging] = useState(false)
  const [showFullText, setShowFullText] = useState(false)

  const [puesto, setPuesto] = useState('')
  const [ubicacion, setUbicacion] = useState('')
  const [modalidad, setModalidad] = useState('cualquiera')
  const [sources, setSources] = useState(['adzuna', 'infojobs'])

  const [serverDemoMode, setServerDemoMode] = useState(false)
  const [useDemo, setUseDemo] = useState(false)
  const [simulatedFailures, setSimulatedFailures] = useState([])

  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState(null)
  const [searchResult, setSearchResult] = useState(null)

  useEffect(() => {
    let active = true
    Promise.all([cvApi.list().catch(() => ({ cvs: [] })), offersApi.health().catch(() => ({ demo_mode: false }))])
      .then(([cvData, healthData]) => {
        if (!active) return
        const latest = cvData?.cvs?.[0] ?? null
        if (latest) {
          setCv(latest)
          const cached = leerBusquedaGuardada()
          if (cached?.cv?.id === latest.id && cached?.searchResult) {
            setSearchResult(cached.searchResult)
          }
        }
        const demo = Boolean(healthData?.demo_mode)
        setServerDemoMode(demo)
        if (demo) setUseDemo(true)
      })
      .finally(() => {
        if (active) setLoadingInitial(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function processFile(file) {
    if (!file) return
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
      setSearchResult(null)
      limpiarBusqueda()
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
    setSources((prev) =>
      prev.includes(sourceId) ? prev.filter((item) => item !== sourceId) : [...prev, sourceId],
    )
  }

  function toggleSimulatedFailure(sourceId) {
    setSimulatedFailures((prev) =>
      prev.includes(sourceId) ? prev.filter((item) => item !== sourceId) : [...prev, sourceId],
    )
  }

  async function executeSearch({ forceDemo = false } = {}) {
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

    const demoActive = serverDemoMode || useDemo || forceDemo
    if (forceDemo) setUseDemo(true)

    const payload = {
      cv_id: cv.id,
      puesto: puesto.trim(),
      ubicacion: ubicacion.trim(),
      modalidad,
      sources,
      ...(demoActive ? { use_demo: true } : {}),
      ...(demoActive && simulatedFailures.length > 0 ? { simulate_failure: simulatedFailures } : {}),
    }

    setSearching(true)
    try {
      const result = await offersApi.search(payload)
      setSearchResult(result)
      guardarBusqueda({
        cv,
        searchParams: { puesto: payload.puesto, ubicacion: payload.ubicacion, modalidad, sources },
        searchResult: result,
      })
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
  const demoEnabled = serverDemoMode || useDemo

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
            disabled={uploading}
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
                value={ubicacion}
                onChange={(e) => setUbicacion(e.target.value)}
              />
            </div>

            <div>
              <label htmlFor="filtro-modalidad">Modalidad</label>
              <select
                id="filtro-modalidad"
                value={modalidad}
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
              {PORTALES.map((portal) => (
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
          </fieldset>

          <div className="demo-panel">
            {!serverDemoMode && (
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={useDemo}
                  onChange={(e) => {
                    setUseDemo(e.target.checked)
                    if (!e.target.checked) setSimulatedFailures([])
                  }}
                />
                <span>Usar modo demostración sin claves reales (ofertas ficticias)</span>
              </label>
            )}

            {demoEnabled && (
              <fieldset className="fieldset fieldset--subtle">
                <legend>Simulación de fallos (modo demostración)</legend>
                <div className="checkbox-row">
                  {PORTALES.map((portal) => (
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
            )}
          </div>

          <ErrorMessage error={searchError} />

          {searchError?.code === 'proveedores_no_disponibles' && !demoEnabled && (
            <div className="inline-actions">
              <button
                type="button"
                className="btn btn--secondary"
                disabled={searching}
                onClick={() => executeSearch({ forceDemo: true })}
              >
                Cargar ofertas ficticias (modo demostración)
              </button>
            </div>
          )}

          <button type="submit" className="btn btn--primary" disabled={searching} aria-busy={searching}>
            {searching ? 'Buscando y clasificando ofertas…' : 'Buscar ofertas'}
          </button>
        </form>
      </section>

      {searching && <Spinner label="Consultando portales y calculando puntuaciones TF-IDF…" />}

      {searchResult && !searching && (
        <section className="card" aria-labelledby="resultados-titulo">
          <div className="card__header">
            <div>
              <h2 id="resultados-titulo">Resultados ordenados por encaje ({searchResult.total})</h2>
              <p className="muted small">{searchResult.ranking_note}</p>
            </div>
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => navigate('/ofertas', { state: { searchResult, cv } })}
            >
              Ir a pantalla de Ofertas
            </button>
          </div>

          {searchResult.demo_mode && (
            <p className="alert alert--info" role="status">
              Mostrando ofertas ficticias del modo demostración.
            </p>
          )}

          {searchResult.warnings?.map((warn) => (
            <p key={`${warn.source}-${warn.code}`} className="alert alert--warning" role="status">
              <strong>Aviso ({ETIQUETA_PORTAL[warn.source] ?? warn.source}):</strong> {warn.message}
            </p>
          ))}

          {searchResult.insufficient_data && (
            <p className="alert alert--warning" role="status">
              <strong>{searchResult.insufficient_data_message || 'Sin datos suficientes'}:</strong> El texto disponible no tiene vocabulario suficiente para calcular similitud TF-IDF.
            </p>
          )}

          {searchResult.offers.length === 0 ? (
            <p className="empty-state" role="status">
              No se encontraron ofertas con esos filtros. Prueba con un puesto más general o amplía la ubicación y modalidad.
            </p>
          ) : (
            <ol className="offer-list">
              {searchResult.offers.map((offer) => (
                <li key={offer.id} className="offer-card">
                  <div className="offer-card__top">
                    <div>
                      <div className="offer-card__badges">
                        <span className="pill">{ETIQUETA_PORTAL[offer.portal] ?? offer.source}</span>
                        {offer.is_demo && <span className="badge">Datos ficticios</span>}
                        <span className="pill pill--muted">
                          {ETIQUETA_MODALIDAD[offer.modality] ?? offer.modality}
                        </span>
                      </div>
                      <h3>{offer.title}</h3>
                      <p className="muted">
                        {[offer.company, offer.location].filter(Boolean).join(' · ') || 'Empresa y ubicación no especificadas'}
                      </p>
                    </div>
                    <div className="offer-card__score">
                      {offer.score !== null ? (
                        <>
                          <strong>{offer.score} %</strong>
                          <span>similitud textual</span>
                        </>
                      ) : (
                        <strong>Sin datos suficientes</strong>
                      )}
                    </div>
                  </div>

                  <p className="offer-card__desc">{offer.description}</p>

                  <div className="offer-card__terms">
                    <div>
                      <span className="small muted">Coincidencias: </span>
                      {offer.matched_terms.length > 0 ? (
                        <span className="inline-tags">
                          {offer.matched_terms.map((term) => (
                            <span key={term} className="tag tag--match">
                              {term}
                            </span>
                          ))}
                        </span>
                      ) : (
                        <span className="small muted">Ninguna detectada</span>
                      )}
                    </div>
                    <div>
                      <span className="small muted">Términos no detectados en tu CV: </span>
                      {offer.missing_terms.length > 0 ? (
                        <span className="inline-tags">
                          {offer.missing_terms.map((term) => (
                            <span key={term} className="tag tag--missing">
                              {term}
                            </span>
                          ))}
                        </span>
                      ) : (
                        <span className="small muted">Ninguno destacado</span>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>
      )}
    </div>
  )
}
