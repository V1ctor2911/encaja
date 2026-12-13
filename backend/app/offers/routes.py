"""Blueprint de ofertas (integrantes 2 y 3).

Pendiente:
- `POST /api/offers/search`: buscar en Adzuna/InfoJobs (o demo), normalizar a
  Offer y ordenar con `services/ranking.py`.
- `POST /api/offers/<offer_id>/dismiss`: crear un Dismissal del usuario actual.
"""

from flask import Blueprint

bp = Blueprint("offers", __name__)
