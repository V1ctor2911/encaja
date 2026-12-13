"""Cliente HTTP para la API de búsqueda de empleo de InfoJobs.

No depende de Flask ni guarda credenciales: recibe `client_id` y `client_secret`
por parámetro y devuelve ofertas normalizadas (`NormalizedOffer`) o lanza
`ProviderError`.
"""

import requests

from .offers_common import (
    NormalizedOffer,
    ProviderError,
    clean_text,
    normalize_modality,
    strip_accents,
)

INFOJOBS_SEARCH_URL = "https://api.infojobs.net/api/9/offer"


def _join_location(item: dict) -> str:
    city = clean_text(item.get("city"))
    province = clean_text((item.get("province") or {}).get("value"))
    if city and province:
        if strip_accents(city).lower() == strip_accents(province).lower():
            return city
        return f"{city}, {province}"
    return city or province


def _build_description(item: dict) -> str:
    parts: list[str] = []
    for key in ("description", "requirementMin"):
        text = clean_text(item.get(key))
        if text and text not in parts:
            parts.append(text)

    study = clean_text((item.get("study") or {}).get("value"))
    if study:
        parts.append(f"Formación: {study}")

    skills = [
        clean_text(skill.get("skill") if isinstance(skill, dict) else skill)
        for skill in (item.get("skillsList") or [])
    ]
    skills = [skill for skill in skills if skill]
    if skills:
        parts.append("Habilidades: " + ", ".join(skills))

    return " ".join(parts).strip()


def search_offers(
    puesto: str,
    ubicacion: str = "",
    modalidad: str = "",
    *,
    client_id: str = "",
    client_secret: str = "",
    timeout: float = 8.0,
    max_results: int = 15,
) -> list[NormalizedOffer]:
    """Consulta InfoJobs enviando solo los filtros necesarios y normaliza la respuesta."""
    if not client_id or not client_secret:
        raise ProviderError(
            "infojobs",
            "credenciales_no_configuradas",
            "InfoJobs no tiene credenciales configuradas en el servidor.",
        )

    query = clean_text(puesto)
    if not query:
        return []

    params: dict[str, object] = {
        "q": query,
        "maxResults": max_results,
    }
    where = clean_text(ubicacion)
    if where:
        params["province"] = strip_accents(where).lower().replace(" ", "-")

    try:
        resp = requests.get(
            INFOJOBS_SEARCH_URL,
            params=params,
            auth=(client_id, client_secret),
            headers={"Accept": "application/json"},
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise ProviderError(
            "infojobs",
            "tiempo_agotado",
            "InfoJobs tardó demasiado en responder.",
        ) from exc
    except requests.RequestException as exc:
        raise ProviderError(
            "infojobs",
            "error_red",
            "No se pudo conectar con InfoJobs.",
        ) from exc

    if resp.status_code in (401, 403):
        raise ProviderError(
            "infojobs",
            "credenciales_invalidas",
            "Las credenciales de InfoJobs no son válidas o no tienen acceso.",
        )
    if resp.status_code == 429:
        raise ProviderError(
            "infojobs",
            "limite_alcanzado",
            "InfoJobs ha alcanzado el límite temporal de peticiones.",
        )
    if resp.status_code >= 400:
        raise ProviderError(
            "infojobs",
            "proveedor_no_disponible",
            f"InfoJobs devolvió un error ({resp.status_code}).",
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise ProviderError(
            "infojobs",
            "respuesta_invalida",
            "La respuesta de InfoJobs no es JSON válido.",
        ) from exc

    if not isinstance(payload, dict):
        raise ProviderError(
            "infojobs",
            "respuesta_invalida",
            "La respuesta de InfoJobs no tiene el formato esperado.",
        )

    raw_items = payload.get("items")
    if raw_items is None:
        raw_items = payload.get("offers")
    offers: list[NormalizedOffer] = []

    for item in raw_items or []:
        if not isinstance(item, dict):
            continue
        external_id = clean_text(item.get("id"))
        title = clean_text(item.get("title"))
        if not external_id or not title:
            continue

        company = clean_text((item.get("author") or {}).get("name"))
        location = _join_location(item)
        description = _build_description(item)
        teleworking = (item.get("teleworking") or {}).get("value")
        detected_modality = normalize_modality(teleworking, f"{title} {description}")

        offers.append(
            NormalizedOffer(
                source="infojobs",
                portal="infojobs",
                external_id=external_id,
                title=title,
                company=company,
                location=location,
                modality=detected_modality,
                description=description,
                url=clean_text(item.get("link")),
            )
        )

    return offers
