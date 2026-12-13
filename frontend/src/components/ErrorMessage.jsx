// Muestra un error de la API (ApiError) o un texto. Se anuncia a lectores de pantalla.
export default function ErrorMessage({ error }) {
  if (!error) return null
  const texto = typeof error === 'string' ? error : error.message
  return (
    <p className="alert alert--error" role="alert">
      {texto}
    </p>
  )
}
