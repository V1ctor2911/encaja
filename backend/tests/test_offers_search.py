"""Pruebas de integración de `POST /api/offers/search`."""

import io

from app import create_app
from app.extensions import db
from app.models import Dismissal, Offer, User
from app.services import adzuna, infojobs
from app.services.offers_common import NormalizedOffer, ProviderError

from .conftest import registrar_y_entrar
from .pdf_helpers import build_pdf_bytes


def _subir_cv_python(client, headers):
    pdf_bytes = build_pdf_bytes(
        [
            "Candidato Demo",
            "Habilidades: Python, Flask, SQL, pytest, Git",
            "Experiencia: Desarrollo de APIs REST con Python y Flask.",
        ]
    )
    resp = client.post(
        "/api/cv",
        headers=headers,
        data={"file": (io.BytesIO(pdf_bytes), "cv.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    return resp.get_json()["cv"]["id"]


def test_busqueda_demo_ordena_python_flask_arriba_y_evita_duplicados(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    cv_id = _subir_cv_python(client, ana)

    resp = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_id, "puesto": "Desarrollador"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["demo_mode"] is True
    assert data["warnings"] == []
    assert data["total"] >= 3
    assert all(o["is_demo"] is True for o in data["offers"])

    # La oferta centrada en Python y Flask debe quedar por encima de Java o React.
    titles = [o["title"] for o in data["offers"]]
    idx_python_flask = next(
        i for i, t in enumerate(titles) if "Python" in t and "Flask" in t
    )
    idx_java = next(i for i, t in enumerate(titles) if "Java" in t)
    assert idx_python_flask < idx_java
    assert data["offers"][idx_python_flask]["score"] > data["offers"][idx_java]["score"]

    # Resumen de lo que falta en el CV, contado sobre todas las ofertas encontradas.
    summary = data["missing_summary"]
    assert summary["total_ofertas"] == data["total"]
    counts = [item["ofertas"] for item in summary["competencias"]]
    assert counts and counts == sorted(counts, reverse=True)
    assert all(0 < n <= data["total"] for n in counts)

    # Repetir la búsqueda no duplica registros en la tabla offers.
    total_offers_before = Offer.query.count()
    resp2 = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_id, "puesto": "Desarrollador"},
    )
    assert resp2.status_code == 200
    assert Offer.query.count() == total_offers_before


def test_busqueda_valida_sin_resultados_devuelve_200_vacio(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    cv_id = _subir_cv_python(client, ana)

    resp = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_id, "puesto": "Astronauta Cuántico"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total"] == 0
    assert data["offers"] == []
    assert data["warnings"] == []


def test_fallo_parcial_en_demo_conserva_el_otro_portal(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    cv_id = _subir_cv_python(client, ana)

    resp = client.post(
        "/api/offers/search",
        headers=ana,
        json={
            "cv_id": cv_id,
            "puesto": "Desarrollador",
            "sources": ["adzuna", "infojobs"],
            "simulate_failure": ["infojobs"],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["warnings"]) == 1
    assert data["warnings"][0]["source"] == "infojobs"
    assert data["total"] > 0
    assert all(o["portal"] == "adzuna" for o in data["offers"])


def test_fallo_de_un_portal_real_conserva_resultados_del_otro(monkeypatch):
    app = create_app(
        "testing",
        overrides={
            "DEMO_MODE": False,
            "ADZUNA_APP_ID": "id",
            "ADZUNA_APP_KEY": "key",
            "INFOJOBS_CLIENT_ID": "cid",
            "INFOJOBS_CLIENT_SECRET": "csec",
        },
    )
    with app.app_context():
        db.create_all()
        client = app.test_client()
        ana = registrar_y_entrar(client, "ana@e.com")
        cv_id = _subir_cv_python(client, ana)

        def _adzuna_ok(*args, **kwargs):
            return [
                NormalizedOffer(
                    source="adzuna",
                    external_id="a1",
                    title="Backend Python Flask",
                    company="Empresa A",
                    location="Madrid",
                    modality="hibrido",
                    description="Python Flask SQL",
                    url="https://adzuna.example/a1",
                )
            ]

        def _infojobs_fail(*args, **kwargs):
            raise ProviderError(
                "infojobs", "tiempo_agotado", "InfoJobs tardó demasiado en responder."
            )

        monkeypatch.setattr(adzuna, "search_offers", _adzuna_ok)
        monkeypatch.setattr(infojobs, "search_offers", _infojobs_fail)

        resp1 = client.post(
            "/api/offers/search",
            headers=ana,
            json={"cv_id": cv_id, "puesto": "Python"},
        )
        assert resp1.status_code == 200
        d1 = resp1.get_json()
        assert d1["demo_mode"] is False
        assert d1["total"] == 1
        assert d1["offers"][0]["source"] == "adzuna"
        assert d1["warnings"][0]["source"] == "infojobs"

        # Sentido inverso: falla Adzuna, se conserva InfoJobs.
        monkeypatch.setattr(
            adzuna,
            "search_offers",
            lambda *a, **k: (_ for _ in ()).throw(
                ProviderError("adzuna", "error_red", "Error de red en Adzuna.")
            ),
        )
        monkeypatch.setattr(
            infojobs,
            "search_offers",
            lambda *a, **k: [
                NormalizedOffer(
                    source="infojobs",
                    external_id="ij1",
                    title="Ingeniero Python",
                    company="Empresa B",
                    location="Barcelona",
                    modality="remoto",
                    description="Python y pytest",
                    url="https://infojobs.example/ij1",
                )
            ],
        )

        resp2 = client.post(
            "/api/offers/search",
            headers=ana,
            json={"cv_id": cv_id, "puesto": "Python"},
        )
        assert resp2.status_code == 200
        d2 = resp2.get_json()
        assert d2["total"] == 1
        assert d2["offers"][0]["source"] == "infojobs"
        assert d2["warnings"][0]["source"] == "adzuna"

        # Fallo total: ambos portales fallan -> 503 distinto de búsqueda sin resultados.
        monkeypatch.setattr(
            infojobs,
            "search_offers",
            lambda *a, **k: (_ for _ in ()).throw(
                ProviderError("infojobs", "error_red", "Error de red en InfoJobs.")
            ),
        )
        resp_total_fail = client.post(
            "/api/offers/search",
            headers=ana,
            json={"cv_id": cv_id, "puesto": "Python"},
        )
        assert resp_total_fail.status_code == 503
        assert resp_total_fail.get_json()["error"]["code"] == "proveedores_no_disponibles"

        db.session.remove()
        db.drop_all()


def test_aislamiento_cv_y_descartes_por_usuario(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    beto = registrar_y_entrar(client, "beto@e.com")
    cv_ana = _subir_cv_python(client, ana)
    cv_beto = _subir_cv_python(client, beto)

    # Beto no puede buscar con el CV de Ana.
    resp_ajeno = client.post(
        "/api/offers/search",
        headers=beto,
        json={"cv_id": cv_ana, "puesto": "Python"},
    )
    assert resp_ajeno.status_code == 404
    assert resp_ajeno.get_json()["error"]["code"] == "recurso_no_encontrado"

    # Ana descarta la primera oferta; deja de salir para Ana pero sí sale para Beto.
    primera = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_ana, "puesto": "Python"},
    ).get_json()["offers"][0]

    user_ana = User.query.filter_by(email="ana@e.com").one()
    db.session.add(Dismissal(user_id=user_ana.id, offer_id=primera["id"]))
    db.session.commit()

    ana_despues = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_ana, "puesto": "Python"},
    ).get_json()["offers"]
    beto_despues = client.post(
        "/api/offers/search",
        headers=beto,
        json={"cv_id": cv_beto, "puesto": "Python"},
    ).get_json()["offers"]

    assert primera["id"] not in [o["id"] for o in ana_despues]
    assert primera["id"] in [o["id"] for o in beto_despues]


def test_validacion_filtros_busqueda(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    cv_id = _subir_cv_python(client, ana)

    sin_puesto = client.post(
        "/api/offers/search", headers=ana, json={"cv_id": cv_id, "puesto": "   "}
    )
    assert sin_puesto.status_code == 400
    assert sin_puesto.get_json()["error"]["code"] == "puesto_requerido"

    sin_fuentes = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_id, "puesto": "Python", "sources": []},
    )
    assert sin_fuentes.status_code == 400
    assert sin_fuentes.get_json()["error"]["code"] == "fuentes_requeridas"

    mod_invalida = client.post(
        "/api/offers/search",
        headers=ana,
        json={"cv_id": cv_id, "puesto": "Python", "modalidad": "telepatia"},
    )
    assert mod_invalida.status_code == 400
    assert mod_invalida.get_json()["error"]["code"] == "modalidad_invalida"
