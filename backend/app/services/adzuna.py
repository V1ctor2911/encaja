"""Cliente HTTP para la API de búsqueda de empleo de Adzuna.

No depende de Flask ni guarda credenciales: recibe los parámetros de configuración
y devuelve ofertas normalizadas (`NormalizedOffer`) o lanza `ProviderError`.
"""

import requests

from .offers_common import NormalizedOffer, ProviderError, clean_text, normalize_modality

ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"


def search_offers(
    puesto: str,
    ubicacion: str = "",
    modalidad: str = "",
    *,
    app_id: str = "",
    app_key: str = "",
    country: str = "es",
    timeout: float = 8.0,
    results_per_page: int = 15,
) -> list[NormalizedOffer]:
    """Consulta Adzuna enviando solo los filtros necesarios y normaliza la respuesta."""
    if not app_id or not app_key:
        raise ProviderError(
            "adzuna",
            "credenciales_no_configuradas",
            "Adzuna no tiene credenciales configuradas en el servidor.",
        )

    query = clean_text(puesto)
    if not query:
        return []

    params: dict[str, object] = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": results_per_page,
        "what": query,
        "content-type": "application/json",
    }
    where = clean_text(ubicacion)
    if where:
        params["where"] = where

    url = ADZUNA_BASE_URL.format(country=clean_text(country) or "es")

    try:
        resp = requests.get(url, params=params, timeout=timeout)
    except requests.Timeout as exc:
        raise ProviderError(
            "adzuna",
            "tiempo_agotado",
            "Adzuna tardó demasiado en responder.",
        ) from exc
    except requests.RequestException as exc:
        raise ProviderError(
            "adzuna",
            "error_red",
            "No se pudo conectar con Adzuna.",
        ) from exc

    if resp.status_code in (401, 403):
        raise ProviderError(
            "adzuna",
            "credenciales_invalidas",
            "Las credenciales de Adzuna no son válidas o no tienen acceso.",
        )
    if resp.status_code == 429:
        raise ProviderError(
            "adzuna",
            "limite_alcanzado",
            "Adzuna ha alcanzado el límite temporal de peticiones.",
        )
    if resp.status_code >= 400:
        raise ProviderError(
            "adzuna",
            "proveedor_no_disponible",
            f"Adzuna devolvió un error ({resp.status_code}).",
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise ProviderError(
            "adzuna",
            "respuesta_invalida",
            "La respuesta de Adzuna no es JSON válido.",
        ) from exc

    if not isinstance(payload, dict):
        raise ProviderError(
            "adzuna",
            "respuesta_invalida",
            "La respuesta de Adzuna no tiene el formato esperado.",
        )

    offers: list[NormalizedOffer] = []
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        external_id = clean_text(item.get("id"))
        title = clean_text(item.get("title"))
        if not external_id or not title:
            continue

        company = clean_text((item.get("company") or {}).get("display_name"))
        location = clean_text((item.get("location") or {}).get("display_name"))
        description = clean_text(item.get("description"))
        contract = clean_text(item.get("contract_type"))
        detected_modality = normalize_modality(contract, f"{title} {description}")

        offers.append(
            NormalizedOffer(
                source="adzuna",
                portal="adzuna",
                external_id=external_id,
                title=title,
                company=company,
                location=location,
                modality=detected_modality,
                description=description,
                url=clean_text(item.get("redirect_url")),
            )
        )

    return offers
