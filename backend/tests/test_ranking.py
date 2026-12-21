"""Pruebas del ranking TF-IDF, tokenización técnica y casos límite."""

from app.services.ranking import INSUFFICIENT_DATA_MESSAGE, rank_offers, tokenize_technical_text


def test_tokenizacion_conserva_tecnologias_especiales():
    tokens = tokenize_technical_text(
        "Experiencia en C++, C#, .NET, Node.js, scikit-learn, CI/CD, TCP/IP, Python y Flask."
    )
    assert "c++" in tokens
    assert "c#" in tokens
    assert ".net" in tokens
    assert "node.js" in tokens
    assert "scikit-learn" in tokens
    assert "ci/cd" in tokens
    assert "tcp/ip" in tokens
    assert "python" in tokens
    assert "flask" in tokens
    assert "y" not in tokens
    assert "experiencia" not in tokens


def test_oferta_python_flask_queda_por_encima_de_oferta_sin_terminos_comunes():
    cv_text = "Desarrollador backend con experiencia en Python, Flask, SQL y API REST."
    offers = [
        {
            "source": "demo",
            "external_id": "2",
            "title": "Especialista en Marketing Digital",
            "company": "Agencia",
            "description": "Campañas SEO, redes sociales y analítica comercial.",
        },
        {
            "source": "demo",
            "external_id": "1",
            "title": "Desarrollador Backend Python y Flask",
            "company": "Tech",
            "description": "Desarrollo de API REST con Python, Flask, SQL y Docker.",
        },
    ]

    result = rank_offers(cv_text, offers)
    assert not result.insufficient_data
    assert result.items[0].offer["external_id"] == "1"
    assert result.items[1].offer["external_id"] == "2"
    assert result.items[0].raw_score > result.items[1].raw_score
    assert "Python" in result.items[0].matched_terms
    assert "Flask" in result.items[0].matched_terms
    assert "Docker" in result.items[0].missing_terms
    assert "Docker" not in result.items[0].matched_terms


def test_ranking_con_c_plus_plus_y_dotnet():
    cv_text = "Ingeniero de software con experiencia en C++, C# y .NET."
    offers = [
        {
            "source": "demo",
            "external_id": "a",
            "title": "Desarrollador Java",
            "company": "X",
            "description": "Java, Spring Boot y Hibernate.",
        },
        {
            "source": "demo",
            "external_id": "b",
            "title": "Desarrollador .NET y C#",
            "company": "Y",
            "description": "Servicios empresariales con C#, .NET y C++.",
        },
    ]

    result = rank_offers(cv_text, offers)
    assert result.items[0].offer["external_id"] == "b"
    assert any(t.lower() in {".net", "c#", "c++"} for t in result.items[0].matched_terms)


def test_vocabulario_vacio_devuelve_sin_datos_suficientes():
    offers = [
        {
            "source": "demo",
            "external_id": "1",
            "title": "Desarrollador Python",
            "company": "X",
            "description": "Python y Flask.",
        }
    ]
    result = rank_offers("de la y el 2024", offers)
    assert result.insufficient_data is True
    assert result.message == INSUFFICIENT_DATA_MESSAGE
    assert result.items[0].score is None


def test_desempate_determinista():
    cv_text = "Python Flask"
    offers = [
        {
            "source": "infojobs",
            "external_id": "2",
            "title": "Beta Python",
            "company": "B",
            "description": "Python",
        },
        {
            "source": "adzuna",
            "external_id": "1",
            "title": "Alfa Python",
            "company": "A",
            "description": "Python",
        },
    ]
    res1 = rank_offers(cv_text, offers)
    res2 = rank_offers(cv_text, list(reversed(offers)))
    assert [i.offer["external_id"] for i in res1.items] == [
        i.offer["external_id"] for i in res2.items
    ]


def test_filtra_relleno_prioriza_tecnologias_y_agrupa_frases_clave():
    cv_text = "Desarrollador con Python, API REST, Docker, Git y CI/CD."
    offers = [
        {
            "source": "demo",
            "external_id": "1",
            "title": "Desarrollador Backend Python y Flask",
            "company": "Tech",
            "description": (
                "Buscamos una persona con experiencia en Python, Flask, API REST, "
                "SQL, SQLite, PostgreSQL, pytest y Git para mantener microservicios web. "
                "Se valora conocimiento de Docker y CI/CD."
            ),
        },
        {
            "source": "demo",
            "external_id": "2",
            "title": "Desarrollador Java Spring Boot",
            "company": "Otro",
            "description": "Proyecto estable con Java y Spring Boot.",
        },
    ]

    result = rank_offers(cv_text, offers)
    top = result.items[0]

    # El relleno editorial no contamina coincidencias ni términos ausentes.
    joined_all = " ".join(top.matched_terms + top.missing_terms).lower()
    for filler in ("buscamos", "persona", "conocimiento", "experiencia", "mantener", "valora"):
        assert filler not in joined_all

    # Agrupa CI/CD y API REST sin duplicar sus partes por separado.
    assert "CI/CD" in top.matched_terms
    assert "API REST" in top.matched_terms
    assert "CI" not in top.matched_terms
    assert "API" not in top.matched_terms

    # Prioriza tecnologías ausentes reales como Flask, PostgreSQL, SQL, SQLite, pytest.
    assert "Flask" in top.missing_terms
    assert "PostgreSQL" in top.missing_terms
    assert "SQL" in top.missing_terms


def test_chips_solo_muestran_competencias_reconocidas():
    # Palabras raras en la búsqueda pesan mucho en TF-IDF, pero no son
    # competencias: no deben aparecer como coincidencias ni como carencias.
    cv = "Desarrollo backend con Java, Spring Boot y Git. Interés en la IA."
    offers = [
        {
            "title": "Principal Architect IA Generativa",
            "description": (
                "Buscamos perfiles sólidos y capaces con experiencia mínima en Java, "
                "Spring Boot, microservicios, AWS y Azure. Entorno flexible, grandes "
                "retos de innovación con IA generativa."
            ),
        },
        {"title": "Camarero", "description": "Atención en sala."},
    ]

    top = rank_offers(cv, offers).items[0]

    assert {"Java", "Spring Boot"} <= set(top.matched_terms)
    assert {"Microservicios", "AWS", "Azure", "IA Generativa"} <= set(top.missing_terms)
    chips = {term.lower() for term in top.matched_terms + top.missing_terms}
    for ruido in ["solidos", "capaces", "minima", "flexible", "grandes", "retos", "innovacion"]:
        assert ruido not in chips
