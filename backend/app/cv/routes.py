"""Blueprint del CV: subida de PDF, extracción de texto y consulta segura.

Recorrido de una petición:
  React `api.postForm('/cv', formData)` -> esta ruta valida la subida y delega
  en `services/pdf_parser.extract_cv` -> guarda una nueva versión de `CV` en
  SQLite asociada a `current_user_id()` -> responde JSON sin modificar versiones
  anteriores.
"""

from flask import Blueprint, current_app, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from werkzeug.utils import secure_filename

from ..errors import ApiError
from ..extensions import db
from ..models import CV
from ..security import current_user_id, get_owned_or_404
from ..services.pdf_parser import PdfParserError, extract_cv

bp = Blueprint("cv", __name__)


@bp.post("")
@jwt_required()
def upload_cv():
    uploaded = request.files.get("file") or request.files.get("cv")
    if uploaded is None or not (uploaded.filename or "").strip():
        raise ApiError(
            400,
            "archivo_requerido",
            "Selecciona un archivo PDF antes de continuar.",
        )

    try:
        parsed = extract_cv(
            uploaded.stream,
            filename=uploaded.filename,
            max_bytes=current_app.config.get("MAX_CONTENT_LENGTH"),
        )
    except PdfParserError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc

    user_id = current_user_id()
    latest_version = (
        db.session.query(func.max(CV.version)).filter_by(user_id=user_id).scalar() or 0
    )
    safe_name = secure_filename(uploaded.filename) or "cv.pdf"

    cv = CV(
        user_id=user_id,
        filename=safe_name,
        text=parsed.text,
        sections=parsed.sections,
        version=latest_version + 1,
    )
    db.session.add(cv)
    db.session.commit()
    return {"cv": cv.to_dict()}, 201


@bp.get("")
@jwt_required()
def list_cvs():
    user_id = current_user_id()
    cvs = CV.query.filter_by(user_id=user_id).order_by(CV.version.desc()).all()
    return {"cvs": [cv.to_dict() for cv in cvs]}


@bp.get("/<int:cv_id>")
@jwt_required()
def get_cv(cv_id: int):
    cv = get_owned_or_404(CV, cv_id)
    return {"cv": cv.to_dict()}
