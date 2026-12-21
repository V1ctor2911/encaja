"""Utilidades para generar PDFs sintéticos en pruebas sin dependencias extra."""


def _pdf_escape(text: str) -> bytes:
    """Codifica texto en WinAnsi/Latin-1 escapando paréntesis y barras."""
    raw = text.encode("latin-1", errors="replace")
    raw = raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    return raw


def build_pdf_bytes(lines: list[str] | None = None, *, word_gap: int = 0) -> bytes:
    """Construye un PDF mínimo válido. Si `lines` está vacío, no tiene texto.

    Con `word_gap` las palabras se separan desplazándolas, sin carácter de
    espacio, como hace LaTeX al justificar. El valor está en milésimas del
    tamaño de letra: 200 con letra de 11 puntos deja un hueco de 2,2 puntos.
    """
    text_ops = []
    if lines:
        text_ops.append(b"BT\n/F1 11 Tf\n50 760 Td\n14 TL\n")
        for idx, line in enumerate(lines):
            if word_gap:
                gap = f" {-word_gap} ".encode("ascii")
                words = [b"(" + _pdf_escape(word) + b")" for word in line.split()]
                show = b"[" + gap.join(words) + b"] TJ\n"
            else:
                show = b"(" + _pdf_escape(line) + b") Tj\n"
            text_ops.append(show if idx == 0 else b"T* " + show)
        text_ops.append(b"ET\n")
    stream = b"".join(text_ops)

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        (
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding >>\nendobj\n"
        ),
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"endstream\nendobj\n"
        ),
    ]

    header = b"%PDF-1.4\n"
    chunks = [header]
    offsets = [0]
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        chunks.append(obj)
        pos += len(obj)

    xref_pos = pos
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for offset in offsets[1:]:
        xref_lines.append(f"{offset:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")

    return b"".join(chunks + xref_lines + [trailer])
