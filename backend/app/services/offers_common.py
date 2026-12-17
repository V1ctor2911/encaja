"""Tipos y utilidades comunes para los buscadores de ofertas.

Separa la representación normalizada de una oferta de los detalles concretos de
Adzuna, InfoJobs o el modo demostración, sin dependencias de Flask.
"""

from dataclasses import dataclass
import re
import unicodedata

MODALIDAD_PRESENCIAL = "presencial"
MODALIDAD_HIBRIDO = "hibrido"
MODALIDAD_REMOTO = "remoto"
MODALIDAD_DESCONOCIDA = "desconocida"
MODALIDADES_VALIDAS = {
    MODALIDAD_PRESENCIAL,
    MODALIDAD_HIBRIDO,
    MODALIDAD_REMOTO,
    MODALIDAD_DESCONOCIDA,
}

# Catálogo compartido entre el analizador de PDF y la clasificación TF-IDF.
KNOWN_SKILLS = (
    "Python",
    "Flask",
    "Django",
    "FastAPI",
    "JavaScript",
    "TypeScript",
    "React",
    "Vue",
    "Angular",
    "Node.js",
    "HTML",
    "CSS",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "Git",
    "GitHub",
    "Linux",
    "AWS",
    "Azure",
    "GCP",
    "Java",
    "Spring",
    "Spring Boot",
    "Hibernate",
    "Maven",
    "C++",
    "C#",
    ".NET",
    "Go",
    "Rust",
    "PHP",
    "Laravel",
    "REST",
    "API REST",
    "GraphQL",
    "SQLAlchemy",
    "scikit-learn",
    "Pandas",
    "NumPy",
    "Pytest",
    "Vitest",
    "Bash",
    "CI/CD",
    "TCP/IP",
    "Terraform",
    "Agile",
    "Scrum",
    "Excel",
    "Power BI",
    "SQL Server",
    "Azure DevOps",
    "Google Ads",
    "SEO",
    "SEM",
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")

_MODALITY_PATTERNS = (
    (MODALIDAD_HIBRIDO, re.compile(r"\b(hibrid[oa]|hybrid|semipresencial|mixto)\b")),
    (
        MODALIDAD_REMOTO,
        re.compile(r"\b(remoto|remote|teletrabajo|100%\s*remoto|full\s*remote)\b"),
    ),
    (
        MODALIDAD_PRESENCIAL,
        re.compile(r"\b(presencial|on-?site|en\s+oficina)\b"),
    ),
)


@dataclass(frozen=True)
class NormalizedOffer:
    """Oferta normalizada lista para persistir en Offer y clasificar con TF-IDF."""

    source: str
    external_id: str
    title: str
    company: str = ""
    location: str = ""
    modality: str = MODALIDAD_DESCONOCIDA
    description: str = ""
    url: str = ""
    portal: str = ""
    expires_at: int | None = None

    def __post_init__(self):
        if not self.portal:
            object.__setattr__(self, "portal", self.source)


class ProviderError(Exception):
    """Error controlado de un proveedor externo de empleo."""

    def __init__(self, source: str, code: str, message: str):
        super().__init__(message)
        self.source = source
        self.code = code
        self.message = message


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def clean_text(value: object) -> str:
    if value is None:
        return ""
    text = _HTML_TAG_RE.sub(" ", str(value))
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_modality(raw_value: object = None, fallback_text: str = "") -> str:
    """Normaliza la modalidad a presencial | hibrido | remoto | desconocida."""
    for candidate in (clean_text(raw_value), clean_text(fallback_text)):
        if not candidate:
            continue
        folded = strip_accents(candidate).lower()
        for modality, pattern in _MODALITY_PATTERNS:
            if pattern.search(folded):
                return modality
    return MODALIDAD_DESCONOCIDA
