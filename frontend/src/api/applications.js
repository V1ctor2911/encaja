import { api } from './client'

export const prepare = (offerId, cvId, method, consent) =>
  api.post(`/apply/${offerId}`, { cv_id: cvId, method, external_consent: consent })

export const review = (id, version, confirmed) =>
  api.post(`/applications/${id}/review`, { draft_version: version, confirmed })

export const download = (id, version) =>
  api.download(`/applications/${id}/pdf?version=${version}`)
