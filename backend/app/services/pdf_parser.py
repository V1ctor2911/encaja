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
# Separa habilidades sin cortar dentro de un paréntesis: «Linux (Ubuntu, Debian)».
_SKILL_SPLIT_RE = re.compile(r"[,;|•\u2022]+(?![^()]*\))")
# Categoría al inicio de una línea de habilidades: «Frameworks y Ecosistema: React».
_SKILL_LABEL_RE = re.compile(r"^([^:,]{2,40}):\s*")
# Más palabras que esto ya es una frase descriptiva, no una habilidad.
MAX_SKILL_WORDS = 4

# Margen horizontal (en puntos) para considerar que dos letras forman una palabra.
# El valor por defecto de pdfplumber (3) pega palabras en textos justificados,
# como los CV de LaTeX, donde los espacios pueden medir menos de 3 puntos.
X_TOLERANCE = 1.5

# Rangos de fechas de un puesto o de unos estudios:
# «Septiembre 2024 – Septiembre 2026», «09-2023 / 6-2027», «2021 - actualidad».
_MONTH = r"\b(?:ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic|jan|apr|aug|dec)[a-zé]*\.?"
_DATE = rf"(?:{_MONTH}\s+(?:de\s+)?|\d{{1,2}}[/.-])?(?:19|20)\d{{2}}"
_DATE_RANGE_RE = re.compile(
    rf"{_DATE}\s*(?:[–—-]|/|\ba\b|\bhasta\b)\s*"
    rf"(?:{_DATE}|actualidad|presente|hoy|present|now|current)",
    re.IGNORECASE,
)
# Una línea final corta y sin punto suele ser la empresa o el centro: «Independiente – Madrid».
MAX_SUBTITLE_CHARS = 90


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
    # habilidades: lista de textos. experiencia y formacion: lista de entradas
    # con titulo, subtitulo, fechas y detalles (ver `_group_entries`).
    sections: dict[str, list]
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


def _continues_previous(previous: str, line: str) -> bool:
    """Una línea continúa la anterior si el PDF cortó la frase al llegar al margen."""
    return line[:1].islower() or previous.endswith((",", "-"))


def _append_item(bucket: list[dict], line: str, *, bullet: bool) -> None:
    """Añade una línea a la sección uniendo las frases partidas por el PDF.

    Solo afecta a lo que se muestra al usuario: el texto completo del CV se
    guarda línea a línea porque la adaptación usa los números de línea.
    Una viñeta marca siempre el inicio de un elemento nuevo.
    """
    if bucket and not bullet and _continues_previous(bucket[-1]["text"], line):
        previous = bucket[-1]["text"]
        if previous.endswith("-") and line[:1].islower():
            # «indivi-» + «duales» -> «individuales»
            bucket[-1]["text"] = previous[:-1] + line
        else:
            bucket[-1]["text"] = f"{previous} {line}"
    else:
        bucket.append({"text": line, "bullet": bullet})


def _is_subtitle(item: dict) -> bool:
    text = item["text"]
    return (
        not item["bullet"]
        and len(text) <= MAX_SUBTITLE_CHARS
        and ":" not in text
        and not text.endswith(".")
    )


def _group_entries(items: list[dict]) -> list[dict]:
    """Agrupa las líneas de experiencia o formación por puesto o por título.

    Cada entrada tiene un rango de fechas como mucho. Empieza una entrada nueva:
    - cuando aparece un segundo rango de fechas (el siguiente puesto), o
    - después de una línea que solo contiene fechas (estudios con las fechas al final).
    """
    entries: list[dict] = []
    current: dict | None = None
    after_dates_line = False

    for item in items:
        text = item["text"]
        match = _DATE_RANGE_RE.search(text)
        starts_entry = (
            current is None
            or (not item["bullet"] and (after_dates_line or (match and current["fechas"])))
        )
        if starts_entry:
            current = {"titulo": "", "subtitulo": "", "fechas": "", "detalles": []}
            entries.append(current)

        rest = text
        if match and not current["fechas"]:
            current["fechas"] = match.group(0).strip()
            rest = text[: match.start()] + text[match.end():]
            rest = re.sub(r"\(\s*\)", "", rest).strip(" –—-·|,")
        after_dates_line = bool(match) and not rest and bool(current["titulo"])
        if not rest:
            continue
        if not current["titulo"] and not item["bullet"]:
            current["titulo"] = rest
        else:
            current["detalles"].append({"text": rest, "bullet": item["bullet"]})

    for entry in entries:
        details = entry["detalles"]
        # Si el bloque solo tiene viñetas, la primera hace de título.
        if not entry["titulo"] and details:
            entry["titulo"] = details.pop(0)["text"]
        # En muchas plantillas la empresa o el centro va al final del bloque.
        if details and _is_subtitle(details[-1]):
            entry["subtitulo"] = details.pop()["text"]
        entry["detalles"] = [detail["text"] for detail in details]
    return entries


def _clean_skill(item: str) -> str:
    return item.strip().rstrip(".;:").strip()


def _extract_sections(text: str) -> dict[str, list]:
    buckets: dict[str, list[dict]] = {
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
                inline_value = _BULLET_PREFIX_RE.sub("", rest.strip()).strip()
                if inline_value and current_section in buckets:
                    buckets[current_section].append({"text": inline_value, "bullet": False})
                continue

        heading_kind = classify_heading(line)
        if heading_kind is not None:
            current_section = None if heading_kind == "otra" else heading_kind
            continue

        if current_section in buckets:
            cleaned_line = _BULLET_PREFIX_RE.sub("", line).strip()
            if cleaned_line:
                _append_item(
                    buckets[current_section],
                    cleaned_line,
                    bullet=cleaned_line != line,
                )

    # Normaliza habilidades combinando las listadas en su sección y las detectadas en el texto.
    skills: list[str] = []
    seen_lower: set[str] = set()

    def _add_skill(candidate: str) -> None:
        item = _clean_skill(candidate)
        if not item or len(item.split()) > MAX_SKILL_WORDS:
            return
        key = strip_accents(item).lower()
        if key not in seen_lower:
            seen_lower.add(key)
            skills.append(item)

    for skill_line in buckets["habilidades"]:
        # Quita la categoría: «Herramientas y CI/CD: Git, Docker» -> «Git, Docker».
        for part in _SKILL_SPLIT_RE.split(_SKILL_LABEL_RE.sub("", skill_line["text"])):
            _add_skill(part)

    # Añade las tecnologías conocidas que no estén ya dentro de otra habilidad,
    # para no repetir «Spring» junto a «Spring Boot» o «GitHub» junto a «GitHub Actions».
    listed = list(skills)
    for known, pattern in _SKILL_PATTERNS:
        if pattern.search(text) and not any(pattern.search(item) for item in listed):
            _add_skill(known)

    return {
        "habilidades": skills,
        "experiencia": _group_entries(buckets["experiencia"]),
        "formacion": _group_entries(buckets["formacion"]),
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
                extracted = page.extract_text(x_tolerance=X_TOLERANCE) or ""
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
