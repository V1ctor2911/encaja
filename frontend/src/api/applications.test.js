import { afterEach, expect, it, vi } from 'vitest'
import { API_URL, tokenStore } from './client'
import { dismiss } from './offers'
import { download, prepare, review } from './applications'
import { offerUrl } from '../download'
import { readSearch, saveSearch } from '../search'

afterEach(() => {
  vi.unstubAllGlobals()
  tokenStore.clear()
})

it('descarta y revisa solo con los identificadores, la versión y las confirmaciones', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(Response.json({ application: { id: 8 } }))
    .mockResolvedValueOnce(Response.json({ application: { approved_version: 2 } }))
  vi.stubGlobal('fetch', fetchMock)
  tokenStore.set('jwt')
  expect(await dismiss(5)).toBeNull()
  await prepare(6, 3, 'gemini', true)
  await review(8, 2, true)
  expect(fetchMock.mock.calls.map(([url, opts]) => [
    url, opts.method, opts.headers.Authorization, JSON.parse(opts.body),
  ])).toEqual([
    [`${API_URL}/offers/5/dismiss`, 'POST', 'Bearer jwt', {}],
    [`${API_URL}/apply/6`, 'POST', 'Bearer jwt', { cv_id: 3, method: 'gemini', external_consent: true }],
    [`${API_URL}/applications/8/review`, 'POST', 'Bearer jwt', { draft_version: 2, confirmed: true }],
  ])
})

it('recupera el PDF aprobado y conserva el nombre recibido de Flask', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('%PDF', {
    headers: { 'Content-Disposition': 'attachment; filename="cv-8-v2.pdf"', 'Content-Type': 'application/pdf' },
  }))
  vi.stubGlobal('fetch', fetchMock)
  tokenStore.set('jwt')
  const { blob, filename } = await download(8, 2)
  expect(fetchMock).toHaveBeenCalledWith(`${API_URL}/applications/8/pdf?version=2`,
    expect.objectContaining({ method: 'GET', headers: { Authorization: 'Bearer jwt' } }))
  expect(filename).toBe('cv-8-v2.pdf')
  expect(await blob.text()).toBe('%PDF')
})

it('solo abre enlaces web de ofertas reales', () => {
  const url = 'https://empleo.example/1'
  expect(offerUrl({ url })).toBe(url)
  expect(offerUrl({ url, is_demo: true })).toBeNull()
  for (const invalid of ['', 'javascript:alert(1)', 'file:///cv', 'https://user:pass@example.org']) {
    expect(offerUrl({ url: invalid })).toBeNull()
  }
})

it('aísla la última búsqueda y excluye el CV de la sesión', () => {
  let stored
  vi.stubGlobal('sessionStorage', {
    getItem: () => stored,
    setItem: (_, value) => { stored = value },
    removeItem: () => { stored = null },
  })
  const result = { cv_id: 4, total: 1, offers: [{ id: 6 }] }
  saveSearch(1, { params: { puesto: 'Python' }, result, cv: { text: 'privado' } })
  expect(stored).not.toContain('privado')
  expect(readSearch(1).result).toEqual(result)
  expect(readSearch(2)).toBeNull()
  saveSearch(null, null)
  expect(readSearch(1)).toBeNull()
})

it('descarta resultados antiguos de demostración y ofertas caducadas', () => {
  const search = { userId: 1, params: {}, result: { offers: [{ id: 1, expires_at: 1 }, { id: 2 }] } }
  vi.stubGlobal('sessionStorage', { getItem: () => JSON.stringify(search) })
  expect(readSearch(1).result.offers).toEqual([{ id: 2 }])
  search.params.use_demo = true
  expect(readSearch(1)).toBeNull()
})
