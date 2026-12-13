"""Pruebas unitarias para los clientes de Adzuna e InfoJobs (sin red real)."""

import pytest
import requests

from app.services import adzuna, infojobs
from app.services.offers_common import MODALIDAD_DESCONOCIDA, ProviderError


class _FakeResponse:
    def __init__(self, status_code=200, payload=None, json_error=False):
        self.status_code = status_code
        self._payload = payload
        self._json_error = json_error

    def json(self):
        if self._json_error:
            raise ValueError("JSON inválido")
        return self._payload


def test_adzuna_requiere_credenciales():
    with pytest.raises(ProviderError) as exc_info:
        adzuna.search_offers("Python", app_id="", app_key="")
    assert exc_info.value.source == "adzuna"
    assert exc_info.value.code == "credenciales_no_configuradas"


def test_adzuna_normaliza_y_envia_solo_filtros_necesarios(monkeypatch):
    captured = {}

    def _fake_get(url, params=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return _FakeResponse(
            200,
            {
                "results": [
                    {
                        "id": "991",
                        "title": "<b>Desarrollador Python</b>",
                        "company": {"display_name": "Acme Tech"},
                        "location": {"display_name": "Madrid"},
                        "description": "Backend con Flask y SQL.",
                        "redirect_url": "https://adzuna.example/991",
                    }
                ]
            },
        )

    monkeypatch.setattr(adzuna.requests, "get", _fake_get)

    offers = adzuna.search_offers(
        "Python",
        "Madrid",
        app_id="mi-id",
        app_key="mi-clave",
        country="es",
        timeout=5.0,
    )

    assert "api.adzuna.com/v1/api/jobs/es/search/1" in captured["url"]
    assert captured["params"]["what"] == "Python"
    assert captured["params"]["where"] == "Madrid"
    assert captured["timeout"] == 5.0
    assert len(offers) == 1
    assert offers[0].source == "adzuna"
    assert offers[0].external_id == "991"
    assert offers[0].title == "Desarrollador Python"
    assert offers[0].company == "Acme Tech"
    assert offers[0].modality == MODALIDAD_DESCONOCIDA


def test_adzuna_maneja_timeout_y_errores_http(monkeypatch):
    def _timeout(*args, **kwargs):
        raise requests.Timeout("timeout")

    monkeypatch.setattr(adzuna.requests, "get", _timeout)
    with pytest.raises(ProviderError) as exc_info:
        adzuna.search_offers("Python", app_id="id", app_key="secret-key")
    assert exc_info.value.code == "tiempo_agotado"
    assert "secret-key" not in exc_info.value.message

    monkeypatch.setattr(
        adzuna.requests, "get", lambda *a, **k: _FakeResponse(401, {})
    )
    with pytest.raises(ProviderError) as exc_auth:
        adzuna.search_offers("Python", app_id="id", app_key="secret-key")
    assert exc_auth.value.code == "credenciales_invalidas"


def test_infojobs_requiere_credenciales():
    with pytest.raises(ProviderError) as exc_info:
        infojobs.search_offers("Python", client_id="", client_secret="")
    assert exc_info.value.source == "infojobs"
    assert exc_info.value.code == "credenciales_no_configuradas"


def test_infojobs_normaliza_modalidad_y_ubicacion(monkeypatch):
    captured = {}

    def _fake_get(url, params=None, auth=None, headers=None, timeout=None):
        captured["params"] = params
        captured["auth"] = auth
        captured["timeout"] = timeout
        return _FakeResponse(
            200,
            {
                "items": [
                    {
                        "id": "ij-42",
                        "title": "Backend Flask",
                        "author": {"name": "Empresa Soluciones"},
                        "city": "Madrid",
                        "province": {"value": "Madrid"},
                        "teleworking": {"value": "Híbrido"},
                        "requirementMin": "Python y Flask.",
                        "skillsList": [{"skill": "Python"}, {"skill": "SQL"}],
                        "link": "https://infojobs.example/ij-42",
                    },
                    {
                        "id": "ij-43",
                        "title": "Analista SQL",
                        "author": {"name": "Datos S.L."},
                        "city": "Alcobendas",
                        "province": {"value": "Madrid"},
                        "description": "Consultas SQL avanzadas.",
                        "link": "https://infojobs.example/ij-43",
                    },
                ]
            },
        )

    monkeypatch.setattr(infojobs.requests, "get", _fake_get)

    offers = infojobs.search_offers(
        "Python",
        "Madrid",
        client_id="cid",
        client_secret="csec",
        timeout=6.0,
    )

    assert captured["params"]["q"] == "Python"
    assert captured["params"]["province"] == "madrid"
    assert captured["auth"] == ("cid", "csec")
    assert captured["timeout"] == 6.0
    assert len(offers) == 2

    assert offers[0].source == "infojobs"
    assert offers[0].location == "Madrid"
    assert offers[0].modality == "hibrido"
    assert "Python" in offers[0].description

    assert offers[1].location == "Alcobendas, Madrid"
    assert offers[1].modality == MODALIDAD_DESCONOCIDA


def test_infojobs_maneja_error_red_y_json_invalido(monkeypatch):
    def _conn_error(*args, **kwargs):
        raise requests.ConnectionError("sin red")

    monkeypatch.setattr(infojobs.requests, "get", _conn_error)
    with pytest.raises(ProviderError) as exc_net:
        infojobs.search_offers("Python", client_id="cid", client_secret="csec")
    assert exc_net.value.code == "error_red"

    monkeypatch.setattr(
        infojobs.requests,
        "get",
        lambda *a, **k: _FakeResponse(200, None, json_error=True),
    )
    with pytest.raises(ProviderError) as exc_json:
        infojobs.search_offers("Python", client_id="cid", client_secret="csec")
    assert exc_json.value.code == "respuesta_invalida"
