"""Extracción y análisis básico de currículums en PDF usando pdfplumber.

Este módulo no depende de Flask: recibe bytes o un flujo binario, valida formato,
tamaño, cifrado y legibilidad, extrae el texto y detecta secciones clave
(habilidades, experiencia y formación).
"""

from dataclasses import dataclass
import io
import re
from typing import BinaryIO

from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdfparser import PDFSyntaxError
import pdfplumber

from .offers_common import KNOWN_SKILLS, strip_accents

MIN_TEXT_CHARS = 20
MIN_ALNUM_WORDS = 3

_HEADING_GROUPS = {
    "habilidades": {
        "habilidades",
        "habilidades tecnicas",
        "competencias",
        "competencias tecnicas",
        "habilidades y competencias",
        "habilidades profesionales",
        "lenguajes de programacion",
        "tecnologias",
        "conocimientos",
        "conocimientos tecnicos",
        "stack",
        "stack tecnico",
        "herramientas",
        "aptitudes",
        "skills",
        "technical skills",
    },
    "experiencia": {
        "experiencia",
        "experiencia laboral",
        "experiencia profesional",
        "experiencia relevante",
        "experiencia laboral y practicas",
        "practicas",
        "trayectoria",
        "trayectoria profesional",
        "historial laboral",
        "experience",
        "work experience",
        "professional experience",
    },
    "formacion": {
        "formacion",
        "formacion academica",
        "formacion complementaria",
        "educacion",
        "estudios",
        "titulacion",
        "titulos",
        "education",
        "academic background",
    },
    "otra": {
        "perfil",
        "perfil profesional",
        "perfil personal",
        "perfil academico",
        "sobre mi",
        "acerca de mi",
        "resumen",
        "resumen profesional",
        "objetivo",
        "objetivo profesional",
        "summary",
        "profile",
        "professional profile",
        "professional summary",
        "about me",
        "idiomas",
        "languages",
        "proyectos",
        "proyectos personales",
        "proyectos destacados",
        "proyectos academicos",
        "proyectos relevantes",
        "projects",
        "personal projects",
        "certificaciones",
        "certifications",
        "contacto",
        "datos de contacto",
        "datos personales",
        "contact",
        "contact information",
        "otros datos",
        "referencias",
    },
}

# Precompilamos patrones con límites seguros para tokens como C++, C#, .NET.
_SKILL_PATTERNS = [
    (
        skill,
        re.compile(
            r"(?i)(?<![A-Za-z0-9_])" + re.escape(skill) + r"(?![A-Za-z0-9_+#])"
        ),
    )
    for skill in KNOWN_SKILLS
]

_BULLET_PREFIX_RE = re.compile(r"^[\-\*\u2022\u25aa\u25e6\·]+\s*")
_SKILL_SPLIT_RE = re.compile(r"[,;|•\u2022]+")


class PdfParserError(Exception):
    """Error controlado al validar o leer un PDF."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ParsedCV:
    """Resultado estructurado de la extracción de un PDF."""

    text: str
    sections: dict[str, list[str]]
    pages: int


def _normalize_heading(line: str) -> str:
    cleaned = _BULLET_PREFIX_RE.sub("", line).strip().rstrip(":").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return strip_accents(cleaned).lower()


def classify_heading(line: str) -> str | None:
    if len(line.strip()) > 60:
        return None
    normalized = _normalize_heading(line)
    if not normalized:
        return None
    for group, aliases in _HEADING_GROUPS.items():
        if normalized in aliases:
            return group
    return None


def detect_known_skills(text: str) -> list[str]:
    found: list[str] = []
    for skill, pattern in _SKILL_PATTERNS:
        if pattern.search(text):
            found.append(skill)
    return found


def _extract_sections(text: str) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = {
        "habilidades": [],
        "experiencia": [],
        "formacion": [],
    }
    current_section: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        # Soporta encabezados seguidos de contenido en la misma línea (p. ej. "Habilidades: Python, SQL")
        if ":" in line:
            prefix, rest = line.split(":", 1)
            heading_kind = classify_heading(prefix)
            if heading_kind is not None:
                current_section = None if heading_kind == "otra" else heading_kind
                inline_value = rest.strip()
                if inline_value and current_section in buckets:
                    buckets[current_section].append(_BULLET_PREFIX_RE.sub("", inline_value).strip())
                continue

        heading_kind = classify_heading(line)
        if heading_kind is not None:
            current_section = None if heading_kind == "otra" else heading_kind
            continue

        if current_section in buckets:
            cleaned_line = _BULLET_PREFIX_RE.sub("", line).strip()
            if cleaned_line:
                buckets[current_section].append(cleaned_line)

    # Normaliza habilidades combinando las listadas en su sección y las detectadas en el texto.
    skills: list[str] = []
    seen_lower: set[str] = set()

    def _add_skill(candidate: str) -> None:
        item = candidate.strip()
        if not item or len(item) > 60:
            return
        key = strip_accents(item).lower()
        if key not in seen_lower:
            seen_lower.add(key)
            skills.append(item)

    for raw_skill_line in buckets["habilidades"]:
        for part in _SKILL_SPLIT_RE.split(raw_skill_line):
            _add_skill(part)

    for known in detect_known_skills(text):
        _add_skill(known)

    return {
        "habilidades": skills,
        "experiencia": buckets["experiencia"],
        "formacion": buckets["formacion"],
    }


def _clean_extracted_text(pages_text: list[str]) -> str:
    cleaned_pages: list[str] = []
    for page_text in pages_text:
        lines = [line.rstrip() for line in page_text.replace("\r\n", "\n").splitlines()]
        joined = "\n".join(lines).strip()
        if joined:
            cleaned_pages.append(joined)
    combined = "\n\n".join(cleaned_pages)
    return re.sub(r"\n{3,}", "\n\n", combined).strip()


def extract_cv(
    source: bytes | BinaryIO,
    *,
    filename: str = "",
    max_bytes: int | None = None,
) -> ParsedCV:
    """Valida un archivo PDF y extrae su texto y secciones principales."""
    if filename and not filename.lower().endswith(".pdf"):
        raise PdfParserError(
            400,
            "formato_invalido",
            "Solo se admiten archivos en formato PDF (.pdf).",
        )

    if isinstance(source, (bytes, bytearray)):
        raw_bytes = bytes(source)
    else:
        raw_bytes = source.read()

    if not raw_bytes:
        raise PdfParserError(
            400,
            "archivo_vacio",
            "El archivo está vacío. Selecciona un PDF válido con tu CV.",
        )

    if max_bytes is not None and len(raw_bytes) > max_bytes:
        max_mb = max(1, max_bytes // (1024 * 1024))
        raise PdfParserError(
            413,
            "archivo_demasiado_grande",
            f"El archivo supera el máximo de {max_mb} MB.",
        )

    if b"%PDF-" not in raw_bytes[:1024]:
        raise PdfParserError(
            400,
            "formato_invalido",
            "El archivo no parece un PDF válido. Sube un documento exportado como PDF.",
        )

    pages_text: list[str] = []
    has_images = False
    page_count = 0

    try:
        with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
            page_count = len(pdf.pages)
            for page in pdf.pages:
                if getattr(page, "images", None):
                    has_images = True
                extracted = page.extract_text() or ""
                if extracted.strip():
                    pages_text.append(extracted)
    except PDFPasswordIncorrect as exc:
        raise PdfParserError(
            422,
            "pdf_cifrado",
            "El PDF está protegido con contraseña o cifrado. Exporta una copia sin contraseña y con texto seleccionable para continuar.",
        ) from exc
    except (PDFSyntaxError, ValueError, TypeError, OSError) as exc:
        raise PdfParserError(
            422,
            "pdf_danado",
            "No se pudo leer el PDF porque está dañado o corrupto. Exporta de nuevo el archivo desde tu editor e inténtalo otra vez.",
        ) from exc
    except Exception as exc:
        # pdfminer puede envolver errores de cifrado en excepciones específicas o genéricas.
        if "password" in str(exc).lower() or "encrypt" in str(exc).lower():
            raise PdfParserError(
                422,
                "pdf_cifrado",
                "El PDF está protegido con contraseña o cifrado. Exporta una copia sin contraseña y con texto seleccionable para continuar.",
            ) from exc
        raise PdfParserError(
            422,
            "pdf_danado",
            "No se pudo procesar el PDF. Comprueba que no esté dañado y vuelve a intentarlo.",
        ) from exc

    full_text = _clean_extracted_text(pages_text)
    words = re.findall(r"[^\W_]{2,}", full_text)
    if len(full_text) < MIN_TEXT_CHARS or len(words) < MIN_ALNUM_WORDS:
        if has_images or page_count > 0:
            raise PdfParserError(
                422,
                "pdf_sin_texto",
                "No se detectó texto seleccionable en el PDF (parece un documento escaneado o solo con imágenes). Exporta tu CV como PDF con texto seleccionable desde Word, Google Docs o LibreOffice.",
            )
        raise PdfParserError(
            422,
            "pdf_sin_texto",
            "El PDF no contiene texto suficiente para analizar tu perfil. Sube una copia con texto seleccionable.",
        )

    sections = _extract_sections(full_text)
    return ParsedCV(text=full_text, sections=sections, pages=page_count)
