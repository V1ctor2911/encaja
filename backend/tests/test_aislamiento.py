"""Aislamiento entre usuarios.

Las rutas reales de CV y candidaturas las implementan los integrantes 2 y 3.
Aquí se prueba el mecanismo común (`get_owned_or_404`) con una ruta mínima
registrada solo para la prueba, que se comporta como lo harán las reales.
"""

import pytest
from flask import Blueprint
from flask_jwt_extended import jwt_required

from app import create_app
from app.extensions import db
from app.models import CV, Application, Offer, User
from app.security import get_owned_or_404

from .conftest import registrar_y_entrar


@pytest.fixture
def app():
    app = create_app("testing")
    bp = Blueprint("prueba", __name__)

    @bp.get("/cv/<int:cv_id>")
    @jwt_required()
    def leer_cv(cv_id):
        return get_owned_or_404(CV, cv_id).to_dict()

    @bp.get("/applications/<int:app_id>")
    @jwt_required()
    def leer_candidatura(app_id):
        return get_owned_or_404(Application, app_id).to_dict()

    app.register_blueprint(bp, url_prefix="/api/prueba")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def _crear_datos(email):
    user = User.query.filter_by(email=email).one()
    cv = CV(user_id=user.id, filename="cv.pdf", text="Python y Flask", sections={})
    offer = Offer(source="demo", external_id=f"of-{email}", title="Desarrollador Flask")
    db.session.add_all([cv, offer])
    db.session.flush()
    solicitud = Application(user_id=user.id, cv_id=cv.id, offer_id=offer.id, draft_text="borrador")
    db.session.add(solicitud)
    db.session.commit()
    return cv.id, solicitud.id


def test_un_usuario_lee_sus_recursos(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    cv_id, app_id = _crear_datos("ana@e.com")
    assert client.get(f"/api/prueba/cv/{cv_id}", headers=ana).status_code == 200
    assert client.get(f"/api/prueba/applications/{app_id}", headers=ana).status_code == 200


def test_otro_usuario_no_puede_leer_aunque_conozca_el_id(client):
    registrar_y_entrar(client, "ana@e.com")
    beto = registrar_y_entrar(client, "beto@e.com")
    cv_id, app_id = _crear_datos("ana@e.com")

    for url in (f"/api/prueba/cv/{cv_id}", f"/api/prueba/applications/{app_id}"):
        resp = client.get(url, headers=beto)
        assert resp.status_code == 404
        assert resp.get_json()["error"]["code"] == "recurso_no_encontrado"
        assert "Python" not in resp.get_data(as_text=True)


def test_ajeno_e_inexistente_responden_igual(client):
    registrar_y_entrar(client, "ana@e.com")
    beto = registrar_y_entrar(client, "beto@e.com")
    cv_id, _ = _crear_datos("ana@e.com")
    ajeno = client.get(f"/api/prueba/cv/{cv_id}", headers=beto)
    inexistente = client.get("/api/prueba/cv/9999", headers=beto)
    assert ajeno.status_code == inexistente.status_code == 404
    assert ajeno.get_json() == inexistente.get_json()


def test_sin_token_no_hay_acceso(client):
    registrar_y_entrar(client, "ana@e.com")
    cv_id, _ = _crear_datos("ana@e.com")
    assert client.get(f"/api/prueba/cv/{cv_id}").status_code == 401
