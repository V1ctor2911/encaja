"""Pruebas de extracción de PDF y rutas de CV."""

import io
from pathlib import Path

from pdfminer.pdfdocument import PDFPasswordIncorrect

from app.models import CV
from app.services import pdf_parser

from .conftest import registrar_y_entrar
from .pdf_helpers import build_pdf_bytes


SAMPLE_CV_LINES = [
    "Ana García López - Desarrolladora Backend",
    "Habilidades:",
    "Python, Flask, SQL, C++, C#, .NET, Git",
    "Experiencia:",
    "- Desarrolladora Python y Flask en Empresa Ficticia (2023-2025)",
    "- Mantenimiento de APIs REST y bases de datos SQLite",
    "Formación:",
    "- Grado en Ingeniería Informática",
]


def test_subida_cv_valido_extrae_texto_y_secciones(client, app):
    cabeceras = registrar_y_entrar(client, "ana@e.com")
    pdf_bytes = build_pdf_bytes(SAMPLE_CV_LINES)

    resp = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(pdf_bytes), "cv_ana.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    cv = resp.get_json()["cv"]
    assert cv["filename"] == "cv_ana.pdf"
    assert cv["version"] == 1
    assert "Ana García López" in cv["text"]
    assert "Python" in cv["sections"]["habilidades"]
    assert "C++" in cv["sections"]["habilidades"]
    assert "C#" in cv["sections"]["habilidades"]
    assert ".NET" in cv["sections"]["habilidades"]
    assert any("Empresa Ficticia" in item for item in cv["sections"]["experiencia"])
    assert any("Ingeniería Informática" in item for item in cv["sections"]["formacion"])


def test_nueva_subida_crea_version_sin_alterar_la_anterior(client, app):
    cabeceras = registrar_y_entrar(client, "ana@e.com")
    pdf_v1 = build_pdf_bytes(["Perfil v1", "Habilidades: Python, Flask"])
    pdf_v2 = build_pdf_bytes(["Perfil v2", "Habilidades: Python, Flask, Docker"])

    r1 = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(pdf_v1), "v1.pdf")},
        content_type="multipart/form-data",
    )
    r2 = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(pdf_v2), "v2.pdf")},
        content_type="multipart/form-data",
    )

    assert r1.status_code == 201
    assert r2.status_code == 201
    cv1 = r1.get_json()["cv"]
    cv2 = r2.get_json()["cv"]
    assert cv1["version"] == 1
    assert cv2["version"] == 2

    leido_v1 = client.get(f"/api/cv/{cv1['id']}", headers=cabeceras).get_json()["cv"]
    assert "Docker" not in leido_v1["text"]
    assert "Perfil v1" in leido_v1["text"]

    lista = client.get("/api/cv", headers=cabeceras).get_json()["cvs"]
    assert [item["version"] for item in lista] == [2, 1]


def test_aislamiento_entre_usuarios_en_cv(client):
    ana = registrar_y_entrar(client, "ana@e.com")
    beto = registrar_y_entrar(client, "beto@e.com")
    pdf_bytes = build_pdf_bytes(SAMPLE_CV_LINES)

    cv_ana = client.post(
        "/api/cv",
        headers=ana,
        data={"file": (io.BytesIO(pdf_bytes), "ana.pdf")},
        content_type="multipart/form-data",
    ).get_json()["cv"]

    resp_ajeno = client.get(f"/api/cv/{cv_ana['id']}", headers=beto)
    resp_inexistente = client.get("/api/cv/99999", headers=beto)
    assert resp_ajeno.status_code == resp_inexistente.status_code == 404
    assert resp_ajeno.get_json() == resp_inexistente.get_json()
    assert client.get("/api/cv", headers=beto).get_json()["cvs"] == []


def test_subida_cv_requiere_token(client):
    pdf_bytes = build_pdf_bytes(SAMPLE_CV_LINES)
    resp = client.post(
        "/api/cv",
        data={"file": (io.BytesIO(pdf_bytes), "cv.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 401


def test_rechaza_archivo_faltante_vacio_y_no_pdf(client):
    cabeceras = registrar_y_entrar(client, "ana@e.com")

    sin_archivo = client.post("/api/cv", headers=cabeceras, data={})
    assert sin_archivo.status_code == 400
    assert sin_archivo.get_json()["error"]["code"] == "archivo_requerido"

    vacio = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(b""), "vacio.pdf")},
        content_type="multipart/form-data",
    )
    assert vacio.status_code == 400
    assert vacio.get_json()["error"]["code"] == "archivo_vacio"

    txt = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(b"Curriculum en texto"), "cv.txt")},
        content_type="multipart/form-data",
    )
    assert txt.status_code == 400
    assert txt.get_json()["error"]["code"] == "formato_invalido"

    falso_pdf = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(b"NO ES UN PDF REAL"), "falso.pdf")},
        content_type="multipart/form-data",
    )
    assert falso_pdf.status_code == 400
    assert falso_pdf.get_json()["error"]["code"] == "formato_invalido"


def test_rechaza_pdf_sin_texto_y_danado(client):
    cabeceras = registrar_y_entrar(client, "ana@e.com")

    sin_texto = build_pdf_bytes([])
    r_sin_texto = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(sin_texto), "escaneado.pdf")},
        content_type="multipart/form-data",
    )
    assert r_sin_texto.status_code == 422
    assert r_sin_texto.get_json()["error"]["code"] == "pdf_sin_texto"
    assert "texto seleccionable" in r_sin_texto.get_json()["error"]["message"].lower()

    danado = b"%PDF-1.4\n%%contenido-corrupto-sin-objetos-validos"
    r_danado = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(danado), "danado.pdf")},
        content_type="multipart/form-data",
    )
    assert r_danado.status_code == 422
    assert r_danado.get_json()["error"]["code"] == "pdf_danado"
    assert CV.query.count() == 0


def test_rechaza_pdf_cifrado(client, monkeypatch):
    cabeceras = registrar_y_entrar(client, "ana@e.com")

    def _raise_encrypted(_stream):
        raise PDFPasswordIncorrect("Encrypted PDF")

    monkeypatch.setattr(pdf_parser.pdfplumber, "open", _raise_encrypted)

    resp = client.post(
        "/api/cv",
        headers=cabeceras,
        data={"file": (io.BytesIO(b"%PDF-1.4\nfake"), "cifrado.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 422
    assert resp.get_json()["error"]["code"] == "pdf_cifrado"
    assert "contraseña" in resp.get_json()["error"]["message"].lower()


def test_rechaza_archivo_demasiado_grande(app):
    from app import create_app

    small_app = create_app("testing", overrides={"MAX_CV_MB": 1, "MAX_CONTENT_LENGTH": 200})
    with small_app.app_context():
        from app.extensions import db

        db.create_all()
        small_client = small_app.test_client()
        cabeceras = registrar_y_entrar(small_client, "ana@e.com")
        grande = build_pdf_bytes(SAMPLE_CV_LINES)
        assert len(grande) > 200

        resp = small_client.post(
            "/api/cv",
            headers=cabeceras,
            data={"file": (io.BytesIO(grande), "grande.pdf")},
            content_type="multipart/form-data",
        )
        assert resp.status_code == 413
        assert resp.get_json()["error"]["code"] == "archivo_demasiado_grande"
        db.session.remove()
        db.drop_all()


def test_fixture_cv_sintetico_es_legible(client):
    cabeceras = registrar_y_entrar(client, "demo@e.com")
    fixture_path = Path(__file__).parent / "fixtures" / "cv_ejemplo_sintetico.pdf"
    assert fixture_path.exists()

    with fixture_path.open("rb") as fh:
        resp = client.post(
            "/api/cv",
            headers=cabeceras,
            data={"file": (fh, fixture_path.name)},
            content_type="multipart/form-data",
        )

    assert resp.status_code == 201
    cv = resp.get_json()["cv"]
    assert "Python" in cv["sections"]["habilidades"]
    assert "Flask" in cv["sections"]["habilidades"]
    assert len(cv["sections"]["experiencia"]) >= 1
    assert len(cv["sections"]["formacion"]) >= 1
