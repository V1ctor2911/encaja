"""Ofertas remotas abiertas a residentes en España desde la API pública."""

from hashlib import sha256
from html import unescape
import time
from urllib.parse import urlsplit

import requests

from .offers_common import MODALIDAD_REMOTO, NormalizedOffer, ProviderError, clean_text

SEARCH_URL = "https://himalayas.app/jobs/api/search"


def _normalize(item, now):
    if not isinstance(item, dict):
        return None
    title = clean_text(item.get("title"))
    guid = item.get("guid")
    link = item.get("applicationLink")
    expiry = item.get("expiryDate")
    if not title or not isinstance(guid, str) or not guid or not isinstance(link, str):
        return None
    if type(expiry) not in (int, float) or expiry <= now:
        return None
    try:
        url = urlsplit(link)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            return None
    except ValueError:
        return None

    # El guid es una URL que puede superar los 120 caracteres de external_id.
    countries = item.get("locationRestrictions")
    location = "Remoto internacional" if not countries else "España"
    if isinstance(countries, list) and len(countries) > 1:
        location = "España y otros países"
    return NormalizedOffer(
        source="himalayas",
        external_id=sha256(guid.encode()).hexdigest(),
        title=title,
        company=clean_text(item.get("companyName")),
        location=location,
        modality=MODALIDAD_REMOTO,
        description=unescape(clean_text(item.get("description") or item.get("excerpt"))),
        url=link,
        expires_at=int(expiry),
    )


def search_offers(puesto: str, *, timeout: float = 8.0) -> list[NormalizedOffer]:
    try:
        response = requests.get(
            SEARCH_URL, params={"q": puesto, "country": "ES"}, timeout=timeout,
            headers={"Accept": "application/json"},
        )
    except requests.Timeout:
        raise ProviderError("himalayas", "tiempo_agotado", "Himalayas tardó demasiado en responder.") from None
    except requests.RequestException:
        raise ProviderError("himalayas", "error_red", "No se pudo conectar con Himalayas.") from None

    if response.status_code == 429:
        raise ProviderError(
            "himalayas", "limite_alcanzado",
            "Himalayas ha alcanzado su límite de consultas. Vuelve a intentarlo más tarde.",
        )
    if response.status_code != 200:
        raise ProviderError(
            "himalayas", "proveedor_no_disponible",
            f"Himalayas devolvió un error ({response.status_code}).",
        )
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise ProviderError("himalayas", "respuesta_invalida", "Himalayas devolvió una respuesta inválida.")

    now = time.time()
    return [offer for item in data["jobs"] if (offer := _normalize(item, now)) is not None]
