"""Blueprints de adaptación y descarga (integrante 3).

Pendiente:
- `POST /api/apply/<offer_id>`: generar el borrador con Gemini.
- `POST /api/applications/<id>/review`: aprobar una versión concreta
  (usa `Application.approve`; `update_draft` invalida la aprobación).
- `GET /api/applications/<id>/pdf`: exportar solo si `is_approved`.
"""

from flask import Blueprint

bp = Blueprint("apply", __name__)
applications_bp = Blueprint("applications", __name__)
