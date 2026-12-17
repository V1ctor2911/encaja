"""Exportación local en memoria. Solo recibe el texto ya aprobado."""

import os
from pathlib import Path
import sys

from jinja2 import Environment, PackageLoader

from .pdf_parser import classify_heading

_templates = Environment(loader=PackageLoader("app"), autoescape=True)


class PdfUnavailable(Exception):
    pass


def generate(approved_text: str) -> bytes:
    # La instalación de Pango solo es necesaria al solicitar la descarga.
    local_pango = Path(sys.prefix) / "pango"
    if sys.platform == "win32" and local_pango.is_dir():
        os.environ.setdefault("WEASYPRINT_DLL_DIRECTORIES", str(local_pango))
    try:
        from weasyprint import HTML, URLFetcher
    except (ImportError, OSError):
        raise PdfUnavailable from None

    html = _templates.get_template("cv.html").render(
        lines=approved_text.split("\n"), is_heading=classify_heading,
    )
    try:
        return HTML(string=html, url_fetcher=URLFetcher(allowed_protocols=())).write_pdf()
    except (OSError, ValueError, RuntimeError):
        raise PdfUnavailable from None
