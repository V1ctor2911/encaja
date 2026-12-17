"""Utilidades de autorización compartidas por todos los blueprints.

Regla del proyecto: la identidad se obtiene SIEMPRE del token, nunca del cuerpo
de la petición, y cada recurso privado se comprueba en el servidor.

Ejemplo en una ruta (integrantes 2 y 3):

    @bp.get("/<int:cv_id>")
    @jwt_required()
    def detalle(cv_id):
        cv = get_owned_or_404(CV, cv_id)
        return cv.to_dict()
"""

from flask_jwt_extended import get_jwt_identity

from .errors import ApiError
from .extensions import db
from .models import Offer


def current_user_id() -> int:
    # Flask-JWT-Extended exige que la identidad ("sub") sea una cadena.
    return int(get_jwt_identity())


def get_offer_or_404(offer_id: int) -> Offer:
    """Las ofertas del catálogo son comunes a todos los usuarios."""
    offer = db.session.get(Offer, offer_id)
    if offer is None:
        raise ApiError(404, "recurso_no_encontrado", "La oferta solicitada no existe.")
    return offer


def get_owned_or_404(model, resource_id: int):
    """Devuelve el recurso si pertenece al usuario del token.

    Si no existe o es de otra persona responde 404 en ambos casos: así no se
    revela si un identificador ajeno existe.
    """
    obj = db.session.get(model, resource_id)
    if obj is None or obj.user_id != current_user_id():
        raise ApiError(404, "recurso_no_encontrado", "El recurso solicitado no existe.")
    return obj
