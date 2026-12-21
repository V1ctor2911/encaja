"""Blueprint de ofertas: búsqueda multiportal, normalización y ranking TF-IDF.

Recorrido de una petición:
  React `api.post('/offers/search', ...)` -> valida JWT, propiedad del CV y
  filtros -> consulta los portales por separado (o el modo de clase explícito)
  -> persiste ofertas evitando duplicados por `(source, external_id)` -> excluye
  descartes del usuario -> ordena con `services/ranking.py` -> responde JSON.

Los descartes se aplican solo al usuario identificado por el JWT.
"""

from flask import Blueprint, current_app, request
from flask_jwt_extended import jwt_required
from sqlalchemy.dialects.sqlite import insert

from ..errors import ApiError
from ..extensions import db
from ..models import CV, Dismissal, Offer, ahora
from ..security import current_user_id, get_offer_or_404, get_owned_or_404
from ..services import adzuna, demo_offers, himalayas, infojobs, suggestions
from ..services.offers_common import (
    MODALIDADES_VALIDAS,
    NormalizedOffer,
    ProviderError,
    clean_text,
    strip_accents,
)
from ..services.ranking import RANKING_DISCLAIMER, rank_offers

bp = Blueprint("offers", __name__)

DEMO_SOURCES = ("adzuna", "infojobs")
ALLOWED_SOURCES = (*DEMO_SOURCES, "himalayas")


def available_sources(config):
    """Configuración declarada. La búsqueda comprueba el acceso efectivo."""
    if config["DEMO_MODE"]:
        return list(DEMO_SOURCES)
    sources = []
    if config["ADZUNA_APP_ID"] and config["ADZUNA_APP_KEY"]:
        sources.append("adzuna")
    if config["INFOJOBS_CLIENT_ID"] and config["INFOJOBS_CLIENT_SECRET"]:
        sources.append("infojobs")
    return [*sources, "himalayas"]


@bp.post("/<int:offer_id>/dismiss")
@jwt_required()
def dismiss_offer(offer_id: int):
    get_offer_or_404(offer_id)
    # La restricción única también protege frente a dos clics simultáneos.
    db.session.execute(
        insert(Dismissal)
        .values(user_id=current_user_id(), offer_id=offer_id)
        .on_conflict_do_nothing(index_elements=["user_id", "offer_id"])
    )
    db.session.commit()
    return "", 204


def _normalize_filter_modality(raw: object) -> str:
    value = strip_accents(clean_text(raw)).lower()
    if not value or value == "cualquiera":
        return ""
    if value not in (MODALIDADES_VALIDAS - {"desconocida"}):
        raise ApiError(
            400,
            "modalidad_invalida",
            "La modalidad debe ser cualquiera, presencial, híbrido o remoto.",
        )
    return value


def _parse_sources(raw: object) -> list[str]:
    if raw is None:
        sources = available_sources(current_app.config)
        return [s for s in sources if s != "himalayas"] or ["himalayas"]
    if not isinstance(raw, list) or not raw:
        raise ApiError(
            400,
            "fuentes_requeridas",
            "Selecciona al menos un portal de búsqueda.",
        )

    selected: list[str] = []
    for item in raw:
        source = clean_text(item).lower()
        if source not in ALLOWED_SOURCES or (current_app.config["DEMO_MODE"] and source not in DEMO_SOURCES):
            raise ApiError(
                400,
                "fuente_invalida",
                "Selecciona uno de los portales disponibles.",
            )
        if source not in selected:
            selected.append(source)
    return selected


def _fetch_from_source(
    source: str,
    puesto: str,
    ubicacion: str,
    modalidad: str,
    *,
    demo_mode: bool,
    simulated_failures: set[str],
) -> list[NormalizedOffer]:
    if demo_mode:
        return demo_offers.search_demo_offers(
            source,
            puesto,
            ubicacion,
            modalidad,
            simulate_failure=(source in simulated_failures),
        )

    timeout = current_app.config["PROVIDER_TIMEOUT_SECONDS"]
    if source == "himalayas":
        if modalidad and modalidad != "remoto":
            raise ProviderError(
                source, "modalidad_no_admitida",
                "Himalayas solo publica empleo remoto. Selecciona «Remoto» o «Cualquiera».",
            )
        return himalayas.search_offers(puesto, timeout=timeout)
    if source == "adzuna":
        return adzuna.search_offers(
            puesto,
            ubicacion,
            modalidad,
            app_id=current_app.config["ADZUNA_APP_ID"],
            app_key=current_app.config["ADZUNA_APP_KEY"],
            country=current_app.config["ADZUNA_COUNTRY"],
            timeout=timeout,
        )
    return infojobs.search_offers(
        puesto,
        ubicacion,
        modalidad,
        client_id=current_app.config["INFOJOBS_CLIENT_ID"],
        client_secret=current_app.config["INFOJOBS_CLIENT_SECRET"],
        timeout=timeout,
    )


def _upsert_offers(normalized_items: list[NormalizedOffer]) -> list[tuple[Offer, NormalizedOffer]]:
    persisted: list[tuple[Offer, NormalizedOffer]] = []
    seen_keys: set[tuple[str, str]] = set()

    for item in normalized_items:
        key = (item.source, item.external_id)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        offer = Offer.query.filter_by(
            source=item.source, external_id=item.external_id
        ).first()
        if offer is None:
            offer = Offer(
                source=item.source,
                external_id=item.external_id,
                title=item.title,
                company=item.company,
                location=item.location,
                modality=item.modality,
                description=item.description,
                url=item.url,
            )
            db.session.add(offer)
        else:
            offer.title = item.title
            offer.company = item.company
            offer.location = item.location
            offer.modality = item.modality
            offer.description = item.description
            offer.url = item.url
            offer.fetched_at = ahora()

        persisted.append((offer, item))

    if persisted:
        db.session.commit()
    return persisted


@bp.post("/search")
@jwt_required()
def search_offers():
    payload = request.get_json(silent=True) or {}

    raw_cv_id = payload.get("cv_id")
    if raw_cv_id is None or isinstance(raw_cv_id, bool):
        raise ApiError(400, "cv_requerido", "Sube o selecciona un CV antes de buscar ofertas.")
    try:
        cv_id = int(raw_cv_id)
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "cv_requerido", "El identificador del CV no es válido.") from exc

    cv = get_owned_or_404(CV, cv_id)

    puesto = clean_text(payload.get("puesto"))
    if not puesto:
        raise ApiError(400, "puesto_requerido", "Indica el puesto que deseas buscar.")

    ubicacion = clean_text(payload.get("ubicacion"))
    modalidad = _normalize_filter_modality(payload.get("modalidad"))
    sources = _parse_sources(payload.get("sources"))

    demo_mode = current_app.config["DEMO_MODE"]
    if not demo_mode and (payload.get("use_demo") or payload.get("simulate_failure")):
        raise ApiError(
            400, "simulacion_desactivada",
            "El servidor usa datos reales. Inicia una nueva búsqueda sin opciones de demostración.",
        )
    simulated_failures: set[str] = set()
    if demo_mode and isinstance(payload.get("simulate_failure"), list):
        simulated_failures = {
            clean_text(src).lower()
            for src in payload["simulate_failure"]
            if clean_text(src).lower() in ALLOWED_SOURCES
        }

    warnings: list[dict[str, str]] = []
    all_normalized: list[NormalizedOffer] = []
    succeeded_sources = 0

    for source in sources:
        try:
            fetched = _fetch_from_source(
                source,
                puesto,
                ubicacion,
                modalidad,
                demo_mode=demo_mode,
                simulated_failures=simulated_failures,
            )
            succeeded_sources += 1
            all_normalized.extend(fetched)
        except ProviderError as exc:
            warnings.append(
                {
                    "source": exc.source,
                    "code": exc.code,
                    "message": exc.message,
                }
            )

    if succeeded_sources == 0:
        reasons = "; ".join(w["message"] for w in warnings)
        raise ApiError(
            503,
            "proveedores_no_disponibles",
            f"No se pudo consultar ningún portal de empleo: {reasons}",
        )

    if modalidad:
        all_normalized = [
            item for item in all_normalized if item.modality == modalidad
        ]

    persisted_pairs = _upsert_offers(all_normalized)

    user_id = current_user_id()
    dismissed_ids = {
        row.offer_id
        for row in Dismissal.query.filter_by(user_id=user_id).all()
    }
    visible_pairs = [
        (offer, item)
        for offer, item in persisted_pairs
        if offer.id not in dismissed_ids
    ]

    by_id = {offer.id: item for offer, item in visible_pairs}
    offers_to_rank = [offer for offer, _ in visible_pairs]

    ranking = rank_offers(cv.text, offers_to_rank)

    serialized_offers = []
    for ranked in ranking.items:
        offer = ranked.offer
        data = offer.to_dict()
        data["portal"] = by_id[offer.id].portal
        data["expires_at"] = by_id[offer.id].expires_at
        data["is_demo"] = offer.source == "demo"
        data["score"] = ranked.score
        data["raw_score"] = ranked.raw_score
        data["matched_terms"] = ranked.matched_terms
        data["missing_terms"] = ranked.missing_terms
        serialized_offers.append(data)

    return {
        "cv_id": cv.id,
        "demo_mode": demo_mode,
        "insufficient_data": ranking.insufficient_data,
        "insufficient_data_message": ranking.message,
        "ranking_note": RANKING_DISCLAIMER,
        "warnings": warnings,
        "total": len(serialized_offers),
        "offers": serialized_offers,
        # Competencias que faltan en el CV, contadas sobre todas las ofertas.
        "missing_summary": suggestions.search_demand(
            cv.text, [f"{item.offer.title}\n{item.offer.description}" for item in ranking.items]
        ),
    }
