import { useEffect, useId, useRef, useState } from 'react'
import {
  ArrowRight, BookOpen, BriefcaseBusiness, ChevronDown, CircleCheck, CloudUpload,
  FileText, MapPin, Monitor, Search, SlidersHorizontal, Upload,
} from 'lucide-react'
import { Link, useNavigate, useOutletContext } from 'react-router-dom'
import * as cvApi from '../api/cv'
import * as offersApi from '../api/offers'
import ErrorMessage from '../components/ErrorMessage'
import PageHeader from '../components/PageHeader'
import Spinner from '../components/Spinner'
import './SubirCV.css'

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

// Puesto o estudios detectados: título, fechas, empresa o centro y detalles.
// Los CV subidos antes de este formato guardan cada línea como texto.
function CvEntries({ items, label }) {
  return (
    <ul className="cv-entries" aria-label={label}>
      {items.map((item, idx) => {
        const entry = typeof item === 'string' ? { titulo: item, detalles: [] } : item
        return (
          <li key={`${idx}-${entry.titulo.slice(0, 20)}`} className="cv-entry">
            <div className="cv-entry__header">
              <strong>{entry.titulo}</strong>
              {entry.fechas && <span className="cv-entry__dates">{entry.fechas}</span>}
            </div>
            {entry.subtitulo && <p className="cv-entry__subtitle">{entry.subtitulo}</p>}
            {entry.detalles?.length > 0 && (
              <ul className="plain-list">
                {entry.detalles.map((detail, i) => <li key={i}>{detail}</li>)}
              </ul>
            )}
          </li>
        )
      })}
    </ul>
  )
}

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
      setSearchError(null)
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
    <div className="search-page">
      <PageHeader title="Prepara tu búsqueda">
        Sube tu CV y elige qué tipo de empleo te interesa.
        {demoEnabled && <span className="badge">Demostración · Datos ficticios</span>}
      </PageHeader>
      <section className="card upload-card" aria-labelledby="subir-titulo">
        <h2 className="section-title" id="subir-titulo"><FileText /> Tu currículum</h2>
        {!cv && <p className="muted">Detectaremos tus habilidades, experiencia y formación para comparar tu perfil con las ofertas.</p>}

        <div
          className={`dropzone ${dragging ? 'dropzone--active' : ''} ${cv ? 'dropzone--ready' : ''}`}
          role="region"
          aria-labelledby={dropTitleId}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          {cv ? (
            <div className="active-cv">
              <CircleCheck size={23} />
              <div>
                <p id={dropTitleId} className="dropzone__title">{cv.filename}</p>
                <p className="small muted">Versión {cv.version} · {cv.text.length.toLocaleString('es-ES')} caracteres</p>
              </div>
            </div>
          ) : (
            <>
              <div className="upload-illustration" aria-hidden="true"><CloudUpload /></div>
              <p id={dropTitleId} className="dropzone__title">{dragging ? 'Suelta tu CV aquí' : 'Arrastra tu CV aquí'}</p>
              <p className="muted small">Solo PDF con texto seleccionable</p>
            </>
          )}
          <input
            ref={fileInputRef}
            id="cv-file"
            type="file"
            accept=".pdf,application/pdf"
            hidden
            aria-label="Currículum en PDF"
            onChange={(e) => processFile(e.target.files?.[0])}
          />
          <button
            type="button"
            className="btn btn--secondary"
            disabled={uploading || searching}
            onClick={() => fileInputRef.current?.click()}
          >
            <Upload /> {uploading ? 'Procesando PDF…' : cv ? 'Cambiar PDF' : 'Seleccionar PDF'}
          </button>
        </div>

        {uploading && <Spinner label="Leyendo el PDF y detectando secciones…" />}
        <ErrorMessage error={uploadError} />

        {cv && (
          <div className="cv-summary">
            <div className="cv-sections">
              <div className="cv-section">
                <h3>Habilidades detectadas</h3>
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

              <details className="cv-section">
                <summary><BriefcaseBusiness /> Experiencia detectada <ChevronDown /></summary>
                {experiencia.length > 0 ? (
                  <CvEntries items={experiencia} label="Experiencia detectada" />
                ) : (
                  <p className="muted small">No se detectó una sección de experiencia con ese encabezado.</p>
                )}
              </details>

              <details className="cv-section">
                <summary><BookOpen /> Formación detectada <ChevronDown /></summary>
                {formacion.length > 0 ? (
                  <CvEntries items={formacion} label="Formación detectada" />
                ) : (
                  <p className="muted small">No se detectó una sección de formación con ese encabezado.</p>
                )}
              </details>
            </div>

            <div className="cv-text-toggle">
              <button
                type="button"
                className="btn btn--ghost"
                aria-expanded={showFullText}
                aria-controls={textPanelId}
                onClick={() => setShowFullText((v) => !v)}
              >
                <FileText /> {showFullText ? 'Ocultar texto extraído' : 'Comprobar texto extraído'}
                <ChevronDown />
              </button>
            </div>

            {showFullText && (
              <div id={textPanelId} className="extracted-text" role="region" aria-label="Texto extraído del PDF">
                <pre>{cv.text}</pre>
              </div>
            )}
          </div>
        )}
      </section>

      <section className="card filter-card" aria-labelledby="filtros-titulo">
        <h2 className="section-title" id="filtros-titulo"><SlidersHorizontal /> Filtros de búsqueda</h2>

        <form onSubmit={handleSearchSubmit} noValidate>
          <div className="form-grid">
            <div>
              <label htmlFor="filtro-puesto">Puesto o palabras clave</label>
              <div className="input-icon">
                <BriefcaseBusiness />
                <input
                  id="filtro-puesto"
                  type="text"
                  required
                  placeholder="Ej. Desarrollador Python"
                  value={puesto}
                  onChange={(e) => setPuesto(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label htmlFor="filtro-ubicacion">Ubicación {!remoteOnly && <span className="muted small">(opcional)</span>}</label>
              <div className="input-icon">
                <MapPin />
                <input
                  id="filtro-ubicacion"
                  type="text"
                  placeholder="Ej. Madrid"
                  value={remoteOnly ? 'España' : ubicacion}
                  disabled={remoteOnly}
                  onChange={(e) => setUbicacion(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label htmlFor="filtro-modalidad">Modalidad</label>
              <div className="input-icon">
                <Monitor />
                <select
                  id="filtro-modalidad"
                  value={remoteOnly ? 'remoto' : modalidad}
                  disabled={remoteOnly}
                  onChange={(e) => setModalidad(e.target.value)}
                >
                  {MODALIDADES.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
                <ChevronDown />
              </div>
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
                Himalayas ofrece puestos remotos para residentes en España.
                {available.length > 1 && ' La ciudad solo se aplica a los demás portales.'}
                {available.length === 1 && ' Para otras modalidades, configura Adzuna o InfoJobs en el servidor.'}
              </p>
            )}
          </fieldset>

          {demoEnabled && (
            <details className="demo-panel">
              <summary>Simular fallos de portales {simulatedFailures.length > 0 && `(${simulatedFailures.length})`} <ChevronDown /></summary>
              <fieldset className="fieldset">
                <legend className="sr-only">Simulación de fallos</legend>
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
            </details>
          )}

          <ErrorMessage error={searchError} />

          <button type="submit" className="btn btn--primary" disabled={searching || uploading} aria-busy={searching}>
            <Search /> {searching ? 'Buscando y clasificando ofertas…' : 'Buscar ofertas'}
          </button>
        </form>
      </section>

      {searching && <Spinner label="Consultando portales y calculando puntuaciones TF-IDF…" />}

      {search && !searching && (
        <Link className="back-results" to="/ofertas">Volver a los resultados de «{search.params.puesto}» <ArrowRight size={18} /></Link>
      )}
    </div>
  )
}
