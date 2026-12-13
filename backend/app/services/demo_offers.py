"""Ofertas ficticias para el modo demostración y pruebas sin conexión.

Permite demostrar la búsqueda multiportal, la normalización al formato común
de `Offer`, el ranking TF-IDF y la tolerancia a fallos de un portal sin
necesitar claves externas de Adzuna ni InfoJobs.
"""

import re

from .offers_common import (
    MODALIDAD_DESCONOCIDA,
    MODALIDAD_HIBRIDO,
    MODALIDAD_PRESENCIAL,
    MODALIDAD_REMOTO,
    NormalizedOffer,
    ProviderError,
    clean_text,
    strip_accents,
)

DEMO_CATALOG: dict[str, tuple[NormalizedOffer, ...]] = {
    "adzuna": (
        NormalizedOffer(
            source="demo",
            portal="adzuna",
            external_id="demo-adz-1",
            title="Desarrollador/a Backend Python y Flask",
            company="Tecnología Ficticia Iberia S.L.",
            location="Madrid",
            modality=MODALIDAD_HIBRIDO,
            description=(
                "Buscamos una persona con experiencia en Python, Flask, API REST, "
                "SQL, SQLite, PostgreSQL, pytest y Git para mantener microservicios web. "
                "Se valora conocimiento de Docker y CI/CD."
            ),
            url="https://ejemplo.invalid/ofertas/demo-adz-1",
        ),
        NormalizedOffer(
            source="demo",
            portal="adzuna",
            external_id="demo-adz-2",
            title="Desarrollador/a Full Stack React y Python",
            company="Nube Ejemplo Labs",
            location="Barcelona",
            modality=MODALIDAD_REMOTO,
            description=(
                "Desarrollo de aplicaciones web con React, JavaScript, TypeScript, "
                "HTML, CSS y servicios backend en Python y FastAPI. Trabajo remoto 100 % "
                "con metodología Scrum."
            ),
            url="https://ejemplo.invalid/ofertas/demo-adz-2",
        ),
        NormalizedOffer(
            source="demo",
            portal="adzuna",
            external_id="demo-adz-3",
            title="Desarrollador/a Backend Java Spring Boot",
            company="Banca Simulada S.A.",
            location="Madrid",
            modality=MODALIDAD_PRESENCIAL,
            description=(
                "Proyecto estable en Java 17, Spring Boot, Hibernate, Oracle SQL, "
                "Maven, Kubernetes y arquitectura de microservicios en entorno presencial."
            ),
            url="https://ejemplo.invalid/ofertas/demo-adz-3",
        ),
        NormalizedOffer(
            source="demo",
            portal="adzuna",
            external_id="demo-adz-4",
            title="Especialista en Marketing Digital y SEO",
            company="Agencia Muestra Comunicación",
            location="Valencia",
            modality=MODALIDAD_DESCONOCIDA,
            description=(
                "Gestión de campañas SEM, Google Ads, analítica web, redacción de "
                "contenidos, redes sociales y posicionamiento SEO para clientes B2B."
            ),
            url="https://ejemplo.invalid/ofertas/demo-adz-4",
        ),
    ),
    "infojobs": (
        NormalizedOffer(
            source="demo",
            portal="infojobs",
            external_id="demo-ij-1",
            title="Ingeniero/a Python, Flask y Datos",
            company="Datos Abiertos Demo S.L.",
            location="Madrid",
            modality=MODALIDAD_REMOTO,
            description=(
                "Participa en el desarrollo de APIs con Python, Flask, SQLAlchemy, "
                "scikit-learn y Pandas. Automatización de pruebas con pytest y "
                "despliegue con Docker y Linux."
            ),
            url="https://ejemplo.invalid/ofertas/demo-ij-1",
        ),
        NormalizedOffer(
            source="demo",
            portal="infojobs",
            external_id="demo-ij-2",
            title="Desarrollador/a .NET y C# Backend",
            company="Soluciones Corporativas Demo",
            location="Sevilla",
            modality=MODALIDAD_HIBRIDO,
            description=(
                "Mantenimiento y evolución de servicios empresariales con C#, .NET, "
                "SQL Server, Azure DevOps y pruebas de integración."
            ),
            url="https://ejemplo.invalid/ofertas/demo-ij-2",
        ),
        NormalizedOffer(
            source="demo",
            portal="infojobs",
            external_id="demo-ij-3",
            title="Desarrollador/a Frontend React y Vite",
            company="Estudio Interfaz Ficticio",
            location="Barcelona",
            modality=MODALIDAD_HIBRIDO,
            description=(
                "Construcción de interfaces accesibles en React, JavaScript, CSS y "
                "consumo de APIs REST. Experiencia con Git y pruebas en Vitest."
            ),
            url="https://ejemplo.invalid/ofertas/demo-ij-3",
        ),
        NormalizedOffer(
            source="demo",
            portal="infojobs",
            external_id="demo-ij-4",
            title="Técnico/a de Sistemas Linux y C++",
            company="Infraestructura Ejemplo S.L.",
            location="Bilbao",
            modality=MODALIDAD_PRESENCIAL,
            description=(
                "Administración de servidores Linux, programación de utilidades en C++, "
                "redes TCP/IP, automatización en Bash y monitorización."
            ),
            url="https://ejemplo.invalid/ofertas/demo-ij-4",
        ),
    ),
}

_STOPWORDS_QUERY = {"de", "en", "y", "con", "para", "la", "el", "los", "las"}


def _query_tokens(puesto: str) -> list[str]:
    folded = strip_accents(clean_text(puesto)).lower()
    tokens = re.findall(r"[a-z0-9.+#-]+", folded)
    return [tok for tok in tokens if tok and tok not in _STOPWORDS_QUERY]


def search_demo_offers(
    portal: str,
    puesto: str,
    ubicacion: str = "",
    modalidad: str = "",
    *,
    simulate_failure: bool = False,
) -> list[NormalizedOffer]:
    """Devuelve ofertas ficticias para un portal o simula un fallo controlado."""
    if simulate_failure:
        label = "Adzuna" if portal == "adzuna" else "InfoJobs"
        raise ProviderError(
            portal,
            "proveedor_no_disponible",
            f"{label} no respondió a tiempo (fallo simulado en modo demostración).",
        )

    catalog = DEMO_CATALOG.get(portal, ())
    tokens = _query_tokens(puesto)
    where = strip_accents(clean_text(ubicacion)).lower()
    mod = strip_accents(clean_text(modalidad)).lower()

    results: list[NormalizedOffer] = []
    for offer in catalog:
        if where and where not in strip_accents(offer.location).lower():
            continue
        if mod and mod != "cualquiera" and offer.modality != mod:
            continue

        if tokens:
            haystack = strip_accents(
                f"{offer.title} {offer.description} {offer.company}"
            ).lower()
            if not any(tok in haystack for tok in tokens):
                continue

        results.append(offer)

    return results
