"""Blueprint del CV (integrante 2).

Pendiente: `POST /api/cv` (multipart/form-data con el PDF) usando
`services/pdf_parser.py`. Protege la ruta con `@jwt_required()` y asigna
`user_id=current_user_id()`; para leer un CV usa `get_owned_or_404(CV, id)`.
"""

from flask import Blueprint

bp = Blueprint("cv", __name__)
