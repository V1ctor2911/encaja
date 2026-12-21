"""Del CV a la descarga, con datos ficticios y sin servicios externos."""

import io
import json

import pdfplumber
import pytest

from app.extensions import db
from app.models import Application, CV, Dismissal, Offer
from app.services import adaptation, gemini, pdf_export

from .conftest import registrar_y_entrar
from .pdf_helpers import build_pdf_bytes


@pytest.fixture
def case(client):
    headers = registrar_y_entrar(client, "ana@example.org")
    lines = [
        "Ana García López",
        "ana@example.org - +34 600 123 456",
        "Formación:",
        "Grado en Ingeniería Informática (2020-2024)",
        "Habilidades: Git, Python, Flask",
        "Experiencia:",
        "API con Flask con el fin de automatizar tareas (2024-2025)",
        "Contacto:",
        "Dirección: Calle Ejemplo 15",
    ]
    cv = client.post(
        "/api/cv", headers=headers,
        data={"file": (io.BytesIO(build_pdf_bytes(lines)), "prueba.pdf")},
    ).get_json()["cv"]
    result = client.post(
        "/api/offers/search", headers=headers,
        json={"cv_id": cv["id"], "puesto": "Python", "use_demo": True},
    ).get_json()
    return headers, cv, result["offers"][0]["id"]


def _prepare(client, case):
    headers, cv, offer_id = case
    response = client.post(f"/api/apply/{offer_id}", headers=headers, json={"cv_id": cv["id"]})
    assert response.status_code == 201
    assert response.get_json()["demo_mode"] is True
    return response.get_json()["application"]


def test_sin_token(client):
    for path in ("offers/1/dismiss", "apply/1", "applications/1/review"):
        assert client.post(f"/api/{path}").status_code == 401
    assert client.get("/api/applications/1/pdf").status_code == 401


def test_descarte_idempotente_y_personal(client, case):
    headers, cv, offer_id = case
    path = f"/api/offers/{offer_id}/dismiss"
    assert client.post(path, headers=headers).status_code == 204
    assert client.post(path, headers=headers).status_code == 204
    assert Dismissal.query.count() == 1
    assert client.post("/api/offers/999/dismiss", headers=headers).status_code == 404
    result = client.post(
        "/api/offers/search", headers=headers, json={"cv_id": cv["id"], "puesto": "Python"},
    ).get_json()
    assert offer_id not in {o["id"] for o in result["offers"]}


def test_preparar_valida_cv_y_oferta(client, case):
    headers, cv, offer_id = case
    for body in ([], {}, {"cv_id": True}, {"cv_id": 1.1}):
        assert client.post(f"/api/apply/{offer_id}", headers=headers, json=body).status_code == 400
    assert client.post("/api/apply/999", headers=headers, json={"cv_id": cv["id"]}).status_code == 404
    assert Application.query.count() == 0


def test_otro_usuario_no_puede_preparar_aprobar_ni_descargar(client, case):
    headers, cv, offer_id = case
    other = registrar_y_entrar(client, "beto@example.org")
    resp = client.post(f"/api/apply/{offer_id}", headers=other, json={"cv_id": cv["id"]})
    assert resp.status_code == 404
    record = _prepare(client, case)
    path = f"/api/applications/{record['id']}"
    body = {"confirmed": True, "draft_version": 1}
    assert client.post(f"{path}/review", headers=other, json=body).status_code == 404
    assert client.post(f"{path}/review", headers=headers, json=body).status_code == 200
    result = client.get(f"{path}/pdf", headers=other)
    missing = client.get("/api/applications/999/pdf", headers=other)
    assert result.status_code == missing.status_code == 404
    assert result.get_json() == missing.get_json()


def test_demo_revisa_version_y_descarga_pdf_real(client, case, monkeypatch):
    monkeypatch.setattr(gemini, "propose", lambda *a, **k: pytest.fail("Llamada externa"))
    headers, cv, _ = case
    record = _prepare(client, case)
    draft = record["draft_text"]
    assert draft != cv["text"] and record["changes"]
    assert "Docker" not in draft and "para automatizar" in draft
    assert db.session.get(CV, cv["id"]).text == cv["text"]
    path = f"/api/applications/{record['id']}"
    assert client.get(f"{path}/pdf", headers=headers).status_code == 409
    for confirmed in (False, 1, "true", None):
        resp = client.post(f"{path}/review", headers=headers, json={
            "confirmed": confirmed, "draft_version": 1,
        })
        assert resp.status_code == 400
    for version in (2, True, "1", None):
        resp = client.post(f"{path}/review", headers=headers, json={
            "confirmed": True, "draft_version": version,
        })
        assert resp.status_code == 409

    approval = {"confirmed": True, "draft_version": 1, "approved_text": "Texto ajeno"}
    assert client.post(f"{path}/review", headers=headers, json=approval).status_code == 200
    assert client.get(f"{path}/pdf?version=2", headers=headers).status_code == 409
    response = client.get(f"{path}/pdf?version=1", headers=headers)
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "attachment" in response.headers["Content-Disposition"]
    assert response.cache_control.no_store
    with pdfplumber.open(io.BytesIO(response.data)) as pdf:
        extracted = "\n".join(page.extract_text() for page in pdf.pages)
    assert extracted.split() == draft.split()
    assert Application.query.one().status == "aprobada"

    second = _prepare(client, case)
    assert second["id"] == record["id"] and second["draft_version"] == 2
    assert second["approved_version"] is None
    assert client.post(f"{path}/review", headers=headers, json=approval).status_code == 409
    assert client.get(f"{path}/pdf", headers=headers).status_code == 409


def test_plantilla_escapa_html_y_no_carga_recursos():
    text = 'Ana Pérez\n<img src="https://ejemplo.invalid/foto"> & <b>Flask</b>'
    with pdfplumber.open(io.BytesIO(pdf_export.generate(text))) as pdf:
        assert pdf.pages[0].extract_text() == text


def _section(ref, text, evidence=None, reason=""):
    return {
        "source_line": ref, "text": text,
        "evidence": [ref] if evidence is None else evidence, "reason": reason,
    }


@pytest.mark.parametrize("refs", [[2], [2, 2], [2, 99], [True, 3]])
def test_rechaza_referencias_omitidas_repetidas_o_falsas(monkeypatch, refs):
    def proposal(sections, *args, **kwargs):
        return {"sections": [
            _section(ref, section["original"])
            for ref, section in zip(refs, sections)
        ]}

    monkeypatch.setattr(gemini, "propose", proposal)
    with pytest.raises(gemini.InvalidProposal):
        adaptation.adapt(
            "Ana\nHabilidades: Python\nExperiencia: API REST", "Python",
            method="gemini", api_key="", model="", timeout=1,
        )


def test_gemini_con_sdk_y_transporte_simulado(app, client, case, monkeypatch):
    from google.genai import _api_client, types

    app.config.update(DEMO_MODE=False, GEMINI_API_KEY="clave-de-prueba")
    headers, cv, _ = case
    offer = Offer(source="adzuna", external_id="1", title="Flask", description="Python y Docker")
    db.session.add(offer)
    db.session.commit()
    path = f"/api/apply/{offer.id}"
    payload = {"cv_id": cv["id"]}
    calls = []

    def fake_request(self, method, url, body, options):
        calls.append(body)
        data = json.loads(body["contents"][0]["parts"][0]["text"])
        if "cv" in data:
            assert data["cv"][0]["source_line"] == 0 and not data["cv"][0]["original"]
            sections = [
                _section(s["source_line"], "" if s["tipo"] == "literal" else s["original"])
                for s in reversed(data["cv"][1:])
            ]
            sections[0] = _section(
                6, "Experiencia:\n- API con Flask para automatizar tareas (2024-2025)",
                reason="Destaco la automatización con Flask que pide la oferta.",
            )
            if len(calls) == 1:
                sections[0]["text"] += "\nCertificación Docker"
            sections.insert(0, _section(
                0, "Conocimientos de Python y experiencia con API en Flask.",
                [5, 6], "Relaciono los conocimientos de Python con el trabajo en Flask.",
            ))
            result = {"sections": sections}
        else:
            assert set(data) == {"edits"} and "Docker" not in str(data)
            profile, job = data["edits"]
            assert len(profile["originals"]) == 2 and "Python" in profile["originals"][0]
            assert job["originals"] == ["Experiencia:\nAPI con Flask con el fin de automatizar tareas (2024-2025)"]
            result = {"checks": [{"source_line": n, "supported": True} for n in (0, 6)]}
        part = {"text": json.dumps(result)}
        return types.HttpResponse(body=json.dumps({"candidates": [{"content": {"parts": [part]}}]}))

    monkeypatch.setattr(_api_client.BaseApiClient, "request", fake_request)
    assert client.post(path, headers=headers, json=payload).status_code == 400
    assert not calls
    payload["external_consent"] = True
    invalid = client.post(path, headers=headers, json=payload)
    assert invalid.status_code == 422
    assert invalid.get_json()["error"]["code"] == "adaptacion_invalida"
    assert Application.query.count() == 0
    assert db.session.get(CV, cv["id"]).text == cv["text"]
    sent = json.dumps(calls[0], ensure_ascii=False)
    assert "Python" in sent and "responseJsonSchema" in sent
    for private in ("García", "ana@example.org", "600", "Calle Ejemplo"):
        assert private not in sent

    valid = client.post(path, headers=headers, json=payload)
    assert valid.status_code == 201
    record = valid.get_json()["application"]
    assert "ana@example.org" in record["draft_text"] and "Calle Ejemplo" in record["draft_text"]
    assert "Perfil profesional\nConocimientos de Python" in record["draft_text"]
    assert record["changes"][0]["source_length"] == 0
    assert record["changes"][0]["evidence_lines"] == [5, 6]
    assert record["changes"][0]["draft_line"] == 3
    assert record["changes"][1]["source_line"] == 6
    assert record["changes"][1]["draft_line"] == 5
    assert "automatización con Flask" in record["changes"][1]["description"]
    assert "API con Flask para automatizar" in record["draft_text"]
    for private in ("García", "ana@example.org", "600", "Calle Ejemplo"):
        assert private not in json.dumps(calls[-1], ensure_ascii=False)
    base = f"/api/applications/{record['id']}"
    client.post(f"{base}/review", headers=headers, json={"confirmed": True, "draft_version": 1})
    assert client.get(f"{base}/pdf", headers=headers).status_code == 200
    assert len(calls) == 3


def test_sin_clave_no_guarda_un_borrador_simulado(app, client, case):
    app.config["DEMO_MODE"] = False
    headers, cv, _ = case
    offer = Offer(source="infojobs", external_id="1", title="Flask")
    db.session.add(offer)
    db.session.commit()
    response = client.post(
        f"/api/apply/{offer.id}", headers=headers, json={"cv_id": cv["id"], "external_consent": True},
    )
    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "gemini_no_disponible"
    assert Application.query.count() == 0


def test_preparar_devuelve_sugerencias_sin_tocar_el_borrador(client, case):
    headers, cv, offer_id = case
    data = client.post(f"/api/apply/{offer_id}", headers=headers, json={"cv_id": cv["id"]}).get_json()

    assert isinstance(data["suggestions"], list) and data["suggestions"]
    for item in data["suggestions"]:
        assert item["tipo"] in {"falta", "solo_habilidades", "perfil"}
        assert item["terminos"] and item["mensaje"]
        # Lo que falta solo se sugiere: no se añade al CV adaptado.
        if item["tipo"] == "falta":
            for term in item["terminos"]:
                assert term not in data["application"]["draft_text"]


def test_adaptacion_local_conserva_el_orden_de_las_secciones(client, case):
    headers, cv, offer_id = case
    record = client.post(
        f"/api/apply/{offer_id}", headers=headers, json={"cv_id": cv["id"]}
    ).get_json()["application"]

    def headings(text):
        # «Habilidades» puede pasar a «Habilidades destacadas»: cuenta como la misma sección.
        names = ("Formación", "Habilidades", "Experiencia", "Contacto")
        return [name for line in text.splitlines() for name in names if line.startswith(name)]

    assert headings(record["draft_text"]) == headings(cv["text"])
    assert not any("adelanta" in change["description"] for change in record["changes"])
