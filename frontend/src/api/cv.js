import { api } from './client'

export function upload(file) {
  const formData = new FormData()
  formData.append('file', file)
  return api.postForm('/cv', formData)
}

export const list = () => api.get('/cv')
export const get = (cvId) => api.get(`/cv/${cvId}`)
