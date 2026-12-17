"""Comprobaciones del texto libre de Gemini, sin datos ni llamadas externas."""

import pytest

from app.services import adaptation, gemini


def _edit(line, text, evidence=None):
    return {
        "source_line": line, "text": text, "reason": "Destaco el desarrollo de API.",
        "evidence": [line] if evidence is None else evidence,
    }


def _adapt(cv):
    return adaptation.adapt(
        cv, "Desarrollador de API con Python, Flask y Docker",
        method="gemini", api_key="prueba", model="prueba", timeout=1,
    )


def test_perfil_existente_proyectos_y_habilidades_con_referencias(monkeypatch):
    cv = "\n".join([
        "María Pérez", "Perfil profesional", "Estudiante de informática.",
        "Proyectos académicos", "Aplicación de reservas. Diseñé una API con Flask.",
        "https://github.com/persona/proyecto", "Habilidades: Git, Python, Flask",
        "Idiomas: Inglés B2",
    ])
    edits = [
        _edit(2, "Perfil profesional\nEstudiante de informática. Diseñé una API de reservas con Flask.", [2, 4]),
        _edit(4, "Proyectos académicos\n- Diseñé con Flask la API de una aplicación de reservas."),
        _edit(7, "Habilidades\nDesarrollo: Python, Flask\nControl de versiones: Git"),
        _edit(8, "Idiomas: Inglés B2"),
    ]
    calls = []

    def generate(data, *args, **kwargs):
        assert "Pérez" not in str(data) and "github.com" not in str(data)
        calls.append(data)
        if "cv" in data:
            assert [s["tipo"] for s in data["cv"]] == ["perfil", "proyectos", "habilidades", "literal"]
            return {"sections": edits}
        assert set(data) == {"edits"} and len(data["edits"]) == 3
        assert data["edits"][0]["originals"] == [s["original"] for s in calls[0]["cv"][:2]]
        return {"checks": [{"source_line": n, "supported": True} for n in (2, 4, 7)]}

    monkeypatch.setattr(gemini, "_generate", generate)
    draft, changes, warnings = _adapt(cv)
    assert not warnings
    assert len(calls) == 2 and len(changes) == 3
    assert draft.startswith("María Pérez\n" + edits[0]["text"]) and "Docker" not in draft
    assert "https://github.com/persona/proyecto\nHabilidades" in draft
    assert changes[0]["evidence_lines"] == [2, 4]
    assert changes[-1]["source_line"] == 7 and changes[-1]["draft_length"] == 3
    assert draft.endswith("Idiomas: Inglés B2")


@pytest.mark.parametrize("change", [
    _edit(2, "Experiencia: Creé API con Flask y Docker en 2025"),
    _edit(2, "Experiencia: Creé API con Flask en 2021"),
    _edit(2, "Experiencia: Creé API con Flask"),
    _edit(2, "Experiencia: Creé API con Flask, mejorando un 50% en 2025"),
    _edit(2, "Experiencia: Certificación profesional en Flask en 2025"),
    _edit(2, "Experiencia: Desarrolladora sénior de API en 2025"),
    _edit(2, "Experiencia: Creé API con Flask en 2025", [3]),
    _edit(2, "Experiencia: Creé API con Flask en 2025", [2, 3]),
    _edit(2, "Experiencia: Creé API con Flask en 2025", []),
    _edit(2, "Experiencia: Creé API con Flask en 2025", [False]),
    _edit(2, "Experiencia: Creé API con Flask en 2025", [99]),
    _edit(2, "Experiencia: Creé API con Flask en 2025\ncorreo@ejemplo.org"),
])
def test_filtra_antes_de_enviar_a_verificacion(monkeypatch, change):
    def propose(*args, **kwargs):
        return {"sections": [change, _edit(3, "Habilidades: Python")]}

    monkeypatch.setattr(gemini, "propose", propose)
    monkeypatch.setattr(gemini, "verify", lambda *a, **k: pytest.fail("No debe llamar al verificador"))
    with pytest.raises(gemini.InvalidProposal):
        _adapt("Ana\nExperiencia: API con Flask en 2025\nHabilidades: Python")


@pytest.mark.parametrize("checks", [
    [{"source_line": 2, "supported": False}],
    [{"source_line": 2, "supported": "true"}],
    [{"source_line": 2, "supported": True}] * 2,
    [{"source_line": 3, "supported": True}],
    [],
])
def test_bloquea_responsabilidades_nuevas_y_verificaciones_invalidas(monkeypatch, checks):
    def generate(data, *args, **kwargs):
        if "cv" in data:
            return {"sections": [_edit(2, "Experiencia: Dirigí el equipo de API en Empresa Nueva.")]}
        return {"checks": checks}

    monkeypatch.setattr(gemini, "_generate", generate)
    with pytest.raises(gemini.InvalidProposal):
        _adapt("Ana\nExperiencia: Ayudé con las pruebas de la API.")


def test_sin_encabezados_separa_contacto_y_texto(monkeypatch):
    def propose(sections, *args, **kwargs):
        assert sections == [{"source_line": 3, "original": "Desarrollé API con Flask.", "tipo": "texto"}]
        return {"sections": [_edit(3, "Desarrollé API con Flask.")]}

    monkeypatch.setattr(gemini, "propose", propose)
    cv = "Ana\n600 123 456\nDesarrollé API con Flask."
    assert _adapt(cv) == (cv, [], [])


def test_impide_duplicar_el_perfil_o_cambiar_una_titulacion(monkeypatch):
    cv = "Ana\nPerfil: Estudiante\nFormación: Grado en Informática"
    original = [_edit(2, "Perfil: Estudiante"), _edit(3, "Formación: Grado en Informática")]
    for items in (
        [_edit(0, "Perfil: Estudiante", [2]), *original],
        [original[0], _edit(3, "Formación: Máster en Informática")],
    ):
        monkeypatch.setattr(gemini, "propose", lambda *a, **k: {"sections": items})
        with pytest.raises(gemini.InvalidProposal):
            _adapt(cv)


@pytest.mark.parametrize("existing", [True, False])
def test_solo_conserva_reformulaciones_respaldadas(monkeypatch, existing):
    profile = "Perfil: Estudiante\n" if existing else ""
    cv = "Ana\n" + profile + "Proyectos: Diseñé una API con Flask."
    project = 3 if existing else 2
    ref = 2 if existing else 0

    def generate(data, *args, **kwargs):
        if "cv" in data:
            return {"sections": [
                _edit(ref, "Perfil: Dirigí equipos de desarrollo de API.", [2, 3] if existing else [2]),
                _edit(project, "Proyectos\n- Diseñé con Flask una API."),
            ]}
        return {"checks": [
            {"source_line": ref, "supported": False},
            {"source_line": project, "supported": True},
        ]}

    monkeypatch.setattr(gemini, "_generate", generate)
    draft, changes, warnings = _adapt(cv)
    assert draft == "Ana\n" + profile + "Proyectos\n- Diseñé con Flask una API."
    assert len(changes) == len(warnings) == 1
    assert changes[0]["source_line"] == project
    assert "Dirigí" not in str((changes, warnings))


@pytest.mark.parametrize("status", [403, 429, 503])
def test_solo_reintenta_saturacion_del_modelo_predeterminado(monkeypatch, status):
    models = []

    def generate(data, *args, **kwargs):
        models.append(kwargs["model"])
        if len(models) == 1:
            raise gemini.GeminiUnavailable(status)
        if "cv" in data:
            return {"sections": [_edit(2, "Perfil profesional\nDesarrollo con Flask.")]}
        return {"checks": [{"source_line": 2, "supported": True}]}

    monkeypatch.setattr(gemini, "_generate", generate)
    args = ("Ana\nPerfil: Desarrollo con Flask", "Flask")
    config = dict(method="gemini", api_key="prueba", model="gemini-3.5-flash-lite", timeout=1)
    if status == 503:
        _, _, warnings = adaptation.adapt(*args, **config)
        assert len(warnings) == 1
        assert models == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.1-flash-lite"]
    else:
        with pytest.raises(gemini.GeminiUnavailable):
            adaptation.adapt(*args, **config)
        assert models == ["gemini-3.5-flash-lite"]
