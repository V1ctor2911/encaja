// La búsqueda se comparte entre las pantallas. Los textos del CV y del
// borrador solo se solicitan al servidor cuando se necesitan.
const KEY = 'encaja.ultimaBusqueda'

export function readSearch(userId, demoMode = false) {
  try {
    const saved = JSON.parse(globalThis.sessionStorage?.getItem(KEY) ?? 'null')
    if (saved?.userId !== userId || !saved.params || !Array.isArray(saved.result?.offers)) return null
    if (Boolean(saved.result.demo_mode || saved.params.use_demo) !== demoMode) return null
    const offers = saved.result.offers.filter((offer) => !offer.expires_at || offer.expires_at * 1000 > Date.now())
    return { ...saved, result: { ...saved.result, offers, total: offers.length } }
  } catch {
    // Navegación privada o datos de otra versión.
  }
  return null
}

export function saveSearch(userId, search) {
  try {
    if (search) {
      const { params, result } = search
      globalThis.sessionStorage?.setItem(KEY, JSON.stringify({ userId, params, result }))
    } else {
      globalThis.sessionStorage?.removeItem(KEY)
    }
  } catch {
    // Sin almacenamiento, Layout conserva los resultados en memoria.
  }
}
