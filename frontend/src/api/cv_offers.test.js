import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_URL, tokenStore } from './client'
import * as cvApi from './cv'
import * as offersApi from './offers'

function respuesta(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Map(),
    json: async () => body,
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  tokenStore.clear()
})

describe('API de CV y ofertas', () => {
  it('envía el PDF como multipart/form-data en /cv', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respuesta(201, { cv: { id: 1, version: 1 } }))
    vi.stubGlobal('fetch', fetchMock)
    tokenStore.set('jwt-token')

    const file = new Blob(['%PDF-1.4'], { type: 'application/pdf' })
    const res = await cvApi.upload(file)

    expect(res.cv.id).toBe(1)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/cv`)
    expect(options.headers.Authorization).toBe('Bearer jwt-token')
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('file')).toBeTruthy()
  })

  it('consulta /cv y /health', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(respuesta(200, { cvs: [{ id: 3 }] }))
      .mockResolvedValueOnce(respuesta(200, { status: 'ok', demo_mode: true }))
    vi.stubGlobal('fetch', fetchMock)

    const cvs = await cvApi.list()
    const health = await offersApi.health()

    expect(cvs.cvs).toHaveLength(1)
    expect(health.demo_mode).toBe(true)
    expect(fetchMock.mock.calls[0][0]).toBe(`${API_URL}/cv`)
    expect(fetchMock.mock.calls[1][0]).toBe(`${API_URL}/health`)
  })

  it('envía los filtros de búsqueda a /offers/search', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respuesta(200, { total: 1, offers: [] }))
    vi.stubGlobal('fetch', fetchMock)
    tokenStore.set('jwt-token')

    await offersApi.search({
      cv_id: 2,
      puesto: 'Python',
      ubicacion: 'Madrid',
      modalidad: 'hibrido',
      sources: ['adzuna', 'infojobs'],
    })

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/offers/search`)
    expect(JSON.parse(options.body)).toEqual({
      cv_id: 2,
      puesto: 'Python',
      ubicacion: 'Madrid',
      modalidad: 'hibrido',
      sources: ['adzuna', 'infojobs'],
    })
  })
})
