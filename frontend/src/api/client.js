// Cliente HTTP común. Todas las pantallas hablan con Flask a través de aquí.
//
// - Añade la cabecera Authorization con el JWT guardado.
// - Envía JSON o multipart/form-data (para el PDF del CV).
// - Convierte los errores {error: {code, message}} de Flask en ApiError.
//
// Uso (integrantes 2 y 3):
//   import { api } from '../api/client'
//   const datos = await api.post('/offers/search', { cv_id, puesto })
//   const cv = await api.postForm('/cv', formData)
//   const pdf = await api.download(`/applications/${id}/pdf`)

export const API_URL = (import.meta.env?.VITE_API_URL ?? 'http://localhost:5000/api').replace(/\/$/, '')

const TOKEN_KEY = 'encaja.token'
let tokenEnMemoria = null

function almacen() {
  try {
    return globalThis.localStorage ?? null
  } catch {
    return null
  }
}

export const tokenStore = {
  get() {
    return tokenEnMemoria ?? almacen()?.getItem(TOKEN_KEY) ?? null
  },
  set(token) {
    tokenEnMemoria = token
    almacen()?.setItem(TOKEN_KEY, token)
  },
  clear() {
    tokenEnMemoria = null
    almacen()?.removeItem(TOKEN_KEY)
  },
}

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

// AuthContext lo sustituye para cerrar la sesión cuando el token deja de valer.
let alCaducarSesion = () => {}
export function onUnauthorized(callback) {
  alCaducarSesion = callback
}

async function request(method, path, { json, formData, responseType = 'json' } = {}) {
  const headers = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`

  let body
  if (formData) {
    body = formData // el navegador pone el boundary del multipart
  } else if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  }

  let resp
  try {
    resp = await fetch(`${API_URL}${path}`, { method, headers, body })
  } catch {
    throw new ApiError(0, 'sin_conexion', 'No se pudo conectar con el servidor. Comprueba que Flask está en marcha.')
  }

  if (!resp.ok) {
    let code = 'error_desconocido'
    let message = `Error ${resp.status}`
    try {
      const datos = await resp.json()
      code = datos?.error?.code ?? code
      message = datos?.error?.message ?? message
    } catch {
      /* respuesta sin JSON */
    }
    if (resp.status === 401 && token) alCaducarSesion(code)
    throw new ApiError(resp.status, code, message)
  }

  if (responseType === 'blob') {
    const disposition = resp.headers.get('Content-Disposition') ?? ''
    const filename = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? 'cv.pdf'
    return { blob: await resp.blob(), filename }
  }
  if (resp.status === 204) return null
  return resp.json()
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, json = {}) => request('POST', path, { json }),
  postForm: (path, formData) => request('POST', path, { formData }),
  download: (path) => request('GET', path, { responseType: 'blob' }),
}
