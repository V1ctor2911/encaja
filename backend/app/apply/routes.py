"""Preparar, revisar y descargar un CV. Ninguna ruta envía la candidatura."""

from io import BytesIO

from flask import Blueprint, current_app, request, send_file
from flask_jwt_extended import jwt_required
from sqlalchemy.orm.exc import StaleDataError

from ..errors import ApiError
from ..extensions import db
from ..models import CV, Application
from ..security import current_user_id, get_offer_or_404, get_owned_or_404
from ..services import adaptation, gemini, pdf_export, suggestions

bp = Blueprint("apply", __name__)
applications_bp = Blueprint("applications", __name__)


def _payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "peticion_invalida", "Se esperaba un objeto JSON.")
    return data


def _outdated():
    return ApiError(409, "version_desactualizada", "El borrador ha cambiado. Vuelve a revisarlo.")


def _save():
    try:
        db.session.commit()
    except StaleDataError:
        db.session.rollback()
        raise _outdated() from None


@bp.post("/<int:offer_id>")
@jwt_required()
def prepare(offer_id):
    data = _payload()
    cv_id = data.get("cv_id")
    if type(cv_id) is not int or not 0 < cv_id < 2**63:
        raise ApiError(400, "cv_requerido", "Selecciona un CV válido.")
    cv = get_owned_or_404(CV, cv_id)
    offer = get_offer_or_404(offer_id)
    config = current_app.config
    demo = config["DEMO_MODE"]
    if demo != (offer.source == "demo"):
        raise ApiError(409, "oferta_desactualizada", "El modo ha cambiado. Repite la búsqueda.")

    consent = data.get("external_consent") is True
    default_method = "gemini" if not demo and (config["GEMINI_API_KEY"] or consent) else "local"
    method = data.get("method", default_method)
    if method not in ("local", "gemini") or (demo and method != "local"):
        raise ApiError(400, "metodo_invalido", "Selecciona un método de adaptación disponible.")
    if method == "gemini" and not consent:
        raise ApiError(400, "consentimiento_requerido", "Confirma que quieres usar Gemini.")
    if method == "gemini" and not config["GEMINI_API_KEY"]:
        raise ApiError(
            503, "gemini_no_disponible",
            "Falta GEMINI_API_KEY en el servidor. Puedes seleccionar la adaptación local.",
        )

    offer_text = f"{offer.title}\n{offer.description}"
    try:
        draft, changes, warnings = adaptation.adapt(
            cv.text, offer_text, method=method,
            api_key=config["GEMINI_API_KEY"], model=config["GEMINI_MODEL"],
            timeout=config["GEMINI_TIMEOUT_SECONDS"],
        )
    except gemini.GeminiUnavailable as error:
        raise ApiError(503, error.code, error.message) from None
    except gemini.InvalidProposal:
        raise ApiError(
            422, "adaptacion_invalida",
            "No se pudo verificar la propuesta con el CV original. Se ha descartado. Vuelve a intentarlo.",
        ) from None

    keys = {"user_id": current_user_id(), "cv_id": cv.id, "offer_id": offer.id}
    application = Application.query.filter_by(**keys).first()
    if application is None:
        application = Application(**keys, draft_text=draft, changes=changes)
        db.session.add(application)
    else:
        application.update_draft(draft, changes)
    _save()
    return {
        "application": application.to_dict(), "demo_mode": demo,
        "method": method, "warnings": warnings,
        # Consejos para la persona; nunca se añaden al borrador.
        "suggestions": suggestions.build(cv.text, offer_text),
    }, 201


@applications_bp.post("/<int:application_id>/review")
@jwt_required()
def review(application_id):
    application = get_owned_or_404(Application, application_id)
    data = _payload()
    if data.get("confirmed") is not True:
        raise ApiError(400, "revision_requerida", "Confirma que has revisado el CV.")
    version = data.get("draft_version")
    if type(version) is not int or version != application.draft_version:
        raise _outdated()
    # Solo se aprueba el texto guardado en el servidor.
    application.approve(version)
    _save()
    return {"application": application.to_dict()}


@applications_bp.get("/<int:application_id>/pdf")
@jwt_required()
def download(application_id):
    application = get_owned_or_404(Application, application_id)
    if not application.is_approved:
        raise ApiError(409, "revision_requerida", "Revisa y aprueba el borrador antes de descargarlo.")
    version = request.args.get("version")
    if version is not None and version != str(application.approved_version):
        raise _outdated()
    try:
        pdf = pdf_export.generate(application.approved_text)
    except pdf_export.PdfUnavailable:
        raise ApiError(
            503, "pdf_no_disponible",
            "No se pudo generar el PDF. Comprueba la instalación de WeasyPrint y Pango.",
        ) from None

    response = send_file(
        BytesIO(pdf), mimetype="application/pdf", as_attachment=True,
        download_name=f"cv-{application.id}-v{application.approved_version}.pdf",
    )
    response.cache_control.no_store = True
    return response
