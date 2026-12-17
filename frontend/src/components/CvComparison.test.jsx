import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import CvComparison from './CvComparison'

it('distingue un perfil nuevo de las secciones que aportan sus datos', () => {
  const cv = { filename: 'cv.pdf', version: 1, text: 'Ana\nHabilidades: Flask\nExperiencia: API' }
  const application = {
    draft_version: 2,
    draft_text: 'Ana\nPerfil profesional\nExperiencia en API. Conocimientos de Flask.\nHabilidades: Flask\nExperiencia: API',
    changes: [{
      source_line: 2, source_length: 0, evidence_lines: [2, 3], draft_line: 2, draft_length: 2,
      description: 'Destaco el desarrollo de API.',
    }],
  }
  const result = renderToStaticMarkup(<CvComparison cv={cv} application={application} />)
  expect(result).toContain('Perfil nuevo → Líneas 2–3')
  expect(result).toContain('Secciones de origen en las líneas 2, 3')
  expect(result).toContain('Destaco el desarrollo de API.')
  expect(result).toContain('<mark>Perfil profesional</mark>')
  expect(result).not.toContain('<mark>Habilidades: Flask</mark>')
})
