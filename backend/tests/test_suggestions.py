"""Sugerencias para mejorar el CV: nunca tocan el CV, solo aconsejan."""

from app.services import suggestions

CV = "\n".join(
    [
        "Ana Ficticia",
        "Perfil:",
        "Desarrolladora web centrada en APIs.",
        "Habilidades: Python, SQL, Docker",
        "Experiencia:",
        "- APIs con Flask y Docker (2024-2025)",
        "Formación:",
        "- Grado en Ingeniería Informática (2020-2024)",
    ]
)
OFFER = "Backend Python\nPython, SQL, Flask, Docker, AWS e inteligencia artificial. Entorno flexible."


def _by_type(items):
    return {item["tipo"]: item for item in items}


def test_tres_tipos_de_sugerencia_con_sus_competencias():
    result = _by_type(suggestions.build(CV, OFFER))

    # Lo que pide la oferta y no está en el CV. «inteligencia artificial» cuenta como IA.
    assert result["falta"]["terminos"] == ["AWS", "IA"]
    # Coincide, pero solo en la lista de habilidades.
    assert result["solo_habilidades"]["terminos"] == ["Python", "SQL"]
    # Está en la experiencia, pero no en el perfil.
    assert result["perfil"]["terminos"] == ["Flask", "Docker"]
    assert "no menciona Flask ni Docker" in result["perfil"]["mensaje"]


def test_nunca_sugiere_palabras_que_no_son_competencias():
    terms = {t for item in suggestions.build(CV, OFFER) for t in item["terminos"]}
    assert "flexible" not in {t.lower() for t in terms}


def test_sin_carencias_ni_mejoras_no_hay_sugerencias():
    cv = "Ana\nPerfil:\nDesarrollo con Python.\nExperiencia:\n- Python en Empresa Ficticia (2024-2025)"
    assert suggestions.build(cv, "Puesto Python") == []


def test_una_competencia_usa_singular():
    item = _by_type(suggestions.build(CV, "Python, SQL, Flask, Docker y Kubernetes"))["falta"]
    assert item["terminos"] == ["Kubernetes"]
    assert item["mensaje"].startswith("La oferta menciona Kubernetes y no aparece en tu CV.")


def test_resumen_de_la_busqueda_cuenta_lo_que_falta_en_cada_oferta():
    offers = [
        "Backend con AWS y Kubernetes",
        "Python y AWS",
        "Python, Docker y AWS en la nube",
        "Camarero",
    ]
    demand = suggestions.search_demand(CV, offers)

    assert demand["total_ofertas"] == 4
    assert demand["competencias"] == [
        {"termino": "AWS", "ofertas": 3},
        {"termino": "Kubernetes", "ofertas": 1},
    ]
