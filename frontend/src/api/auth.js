import { api } from './client'

export const register = (email, password) => api.post('/auth/register', { email, password })
export const login = (email, password) => api.post('/auth/login', { email, password })
export const me = () => api.get('/auth/me')
