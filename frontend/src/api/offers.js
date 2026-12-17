import { api } from './client'

export const health = () => api.get('/health')
export const search = (params) => api.post('/offers/search', params)
export const dismiss = (offerId) => api.post(`/offers/${offerId}/dismiss`)
