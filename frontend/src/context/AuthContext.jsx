import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import * as authApi from '../api/auth'
import { onUnauthorized, tokenStore } from '../api/client'
import { saveSearch } from '../search'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  // Mientras comprobamos un token guardado no sabemos si hay sesión.
  const [checking, setChecking] = useState(() => Boolean(tokenStore.get()))
  const [sessionMessage, setSessionMessage] = useState('')

  const logout = useCallback((message = '') => {
    tokenStore.clear()
    saveSearch(null, null)
    setUser(null)
    setSessionMessage(message)
  }, [])

  useEffect(() => {
    onUnauthorized(() => logout('Tu sesión ha caducado. Vuelve a iniciar sesión.'))
  }, [logout])

  // Recuperar la sesión al recargar la página.
  useEffect(() => {
    if (!tokenStore.get()) return
    authApi
      .me()
      .then((datos) => setUser(datos.user))
      .catch(() => tokenStore.clear())
      .finally(() => setChecking(false))
  }, [])

  const login = useCallback(async (email, password) => {
    const datos = await authApi.login(email, password)
    tokenStore.set(datos.access_token)
    setSessionMessage('')
    setUser(datos.user)
    return datos.user
  }, [])

  const register = useCallback(
    async (email, password) => {
      await authApi.register(email, password)
      return login(email, password)
    },
    [login],
  )

  const value = useMemo(
    () => ({ user, checking, sessionMessage, login, register, logout }),
    [user, checking, sessionMessage, login, register, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth debe usarse dentro de <AuthProvider>')
  return ctx
}
