import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, API_URL, onUnauthorized, tokenStore } from './client'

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

describe('cliente HTTP', () => {
  it('envía JSON y la cabecera Authorization', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respuesta(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    tokenStore.set('abc')

    await api.post('/auth/login', { email: 'a@e.com' })

    const [url, opciones] = fetchMock.mock.calls[0]
    expect(url).toBe(`${API_URL}/auth/login`)
    expect(opciones.headers.Authorization).toBe('Bearer abc')
    expect(opciones.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(opciones.body)).toEqual({ email: 'a@e.com' })
  })

  it('convierte el error JSON de Flask en ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        respuesta(401, { error: { code: 'credenciales_invalidas', message: 'Correo o contraseña incorrectos.' } }),
      ),
    )
    const err = await api.post('/auth/login', {}).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.code).toBe('credenciales_invalidas')
    expect(err.status).toBe(401)
  })

  it('avisa de sesión caducada solo si había token', async () => {
    const callback = vi.fn()
    onUnauthorized(callback)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(401, { error: { code: 'sesion_caducada' } })))

    await api.get('/auth/me').catch(() => {})
    expect(callback).not.toHaveBeenCalled()

    tokenStore.set('caducado')
    await api.get('/auth/me').catch(() => {})
    expect(callback).toHaveBeenCalledWith('sesion_caducada')
  })

  it('distingue la falta de conexión', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const err = await api.get('/health').catch((e) => e)
    expect(err.code).toBe('sin_conexion')
  })

  it('no fija Content-Type al enviar multipart', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respuesta(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    const fd = new FormData()
    fd.append('file', new Blob(['%PDF']), 'cv.pdf')
    await api.postForm('/cv', fd)
    const [, opciones] = fetchMock.mock.calls[0]
    expect(opciones.headers['Content-Type']).toBeUndefined()
    expect(opciones.body).toBe(fd)
  })
})
