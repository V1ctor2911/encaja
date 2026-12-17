"""Contrato del modo normal. Solo se sustituye el transporte en las pruebas."""

import time

import pytest

from app.models import Application
from app.services import demo_offers, gemini, himalayas

from .conftest import registrar_y_entrar
from .test_offers_search import _subir_cv_python


@pytest.fixture
def live(app, client, monkeypatch):
    app.config["DEMO_MODE"] = False
    headers = registrar_y_entrar(client, "local@example.org")
    cv_id = _subir_cv_python(client, headers)

    def unexpected(*args, **kwargs):
        pytest.fail("No debe usarse una simulación ni llamarse a Gemini en la adaptación local")

    monkeypatch.setattr(demo_offers, "search_demo_offers", unexpected)
    monkeypatch.setattr(gemini, "propose", unexpected)
    return headers, {"cv_id": cv_id, "puesto": "Python"}


class Response:
    status_code = 200

    def json(self):
        item = {
            "title": "Python Engineer",
            "companyName": "Empresa de prueba",
            "description": "<p>Python &amp; Flask</p> <p>Docker</p>",
            "locationRestrictions": ["Spain"],
            "applicationLink": "https://himalayas.app/companies/example/jobs/python?utm_source=api",
            "guid": "https://himalayas.app/companies/example/jobs/python",
            "expiryDate": int(time.time()) + 3600,
        }
        return {"jobs": [
            item, dict(item, expiryDate=1, guid="caducada"),
            dict(item, applicationLink="javascript:false", guid="insegura"),
        ]}


def test_sin_claves_busca_en_himalayas_y_adapta_sin_enviar_cv(client, live, monkeypatch):
    headers, payload = live
    calls = []

    def get(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(himalayas.requests, "get", get)
    health = client.get("/api/health").get_json()
    assert health["sources"] == ["himalayas"]
    assert not health["gemini_configured"]
    result = client.post("/api/offers/search", headers=headers, json=payload).get_json()
    assert result["total"] == 1 and not result["demo_mode"]
    offer = result["offers"][0]
    assert offer["source"] == "himalayas" and not offer["is_demo"]
    assert offer["description"] == "Python & Flask Docker"
    assert offer["url"].endswith("?utm_source=api")
    assert offer["modality"] == "remoto"
    assert "Docker" in offer["missing_terms"]
    resp = client.post(
        f"/api/apply/{offer['id']}", headers=headers,
        json={"cv_id": payload["cv_id"], "method": "local", "external_consent": False},
    )
    assert resp.status_code == 201
    assert resp.get_json()["method"] == "local" and not resp.get_json()["demo_mode"]
    record = resp.get_json()["application"]
    assert "Docker" not in record["draft_text"]
    assert "Habilidades destacadas: Python, Flask" in record["draft_text"]
    assert record["changes"]
    assert len(calls) == 1
    assert calls[0][0] == himalayas.SEARCH_URL
    assert calls[0][1]["params"] == {"q": "Python", "country": "ES"}


def test_modo_real_rechaza_simulaciones_y_cuotas_agotadas(client, live, monkeypatch):
    headers, payload = live
    for flags in ({"use_demo": True}, {"simulate_failure": ["infojobs"]}):
        response = client.post("/api/offers/search", headers=headers, json=payload | flags)
        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == "simulacion_desactivada"

    limited = Response()
    limited.status_code = 429
    monkeypatch.setattr(himalayas.requests, "get", lambda *a, **k: limited)
    response = client.post("/api/offers/search", headers=headers, json=payload)
    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "proveedores_no_disponibles"
    assert Application.query.count() == 0
