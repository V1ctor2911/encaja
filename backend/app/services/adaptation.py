"""Adaptación local o con Gemini, con referencias al CV original."""

from collections import Counter
import re

from . import gemini
from .offers_common import KNOWN_SKILLS, strip_accents
from .pdf_parser import classify_heading, detect_known_skills
from .ranking import rank_offers, tokenize_technical_text

_CONTACT = re.compile(
    r"@|https?://|www\.|linkedin\.|github\.|(?:\d[ ().-]*){9,}|"
    r"\b(?:contacto|contact|direccion|domicilio|telefono|movil|email|correo|dni|nie|"
    r"address|phone|datos personales|fecha de nacimiento)\b|"
    r"^\s*(?:calle|avenida|plaza|c/)\s",
    re.IGNORECASE | re.MULTILINE,
)
_SKILLS = {skill.casefold() for skill in KNOWN_SKILLS}
_PROFILE = re.compile(
    r"^(perfil|sobre mi|acerca de mi|resumen|objetivo|summary|profile|professional (profile|summary)|about me)\b"
)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?%?")
_CERTIFICATE = re.compile(r"\b(?:certific\w*|certified|acreditad\w*)\b", re.I)
_LEVEL = re.compile(r"\b(?:senior|sr|junior|jr|lead|expert[oa]?|advanced|avanzad[oa])\b")


def _kind(label):
    group = classify_heading(label)
    if not group:
        return "texto"
    name = strip_accents(label).lower().strip().lstrip("-*• ")
    if _PROFILE.match(name):
        return "perfil"
    if group == "formacion" or name in {"idiomas", "languages", "certificaciones", "certifications"}:
        return "literal"
    if name.startswith(("proyectos", "projects", "personal projects")):
        return "proyectos"
    return group


def _profile_text(text, sections):
    """Separa el perfil de la cabecera incluso si el modelo omite el título."""
    first = text.split("\n", 1)[0].partition(":")[0]
    if _kind(first) == "perfil":
        return text
    labels = [s["original"].split("\n", 1)[0].partition(":")[0].strip() for s in sections]
    for label in labels:
        if _kind(label) == "perfil":
            return f"{label}\n{text}"
    english = {"experience", "work experience", "professional experience", "skills",
               "technical skills", "education", "projects", "personal projects"}
    title = "Professional summary" if any(label.lower() in english for label in labels) else "Perfil profesional"
    return f"{title}\n{text}"


def _blocks(text):
    """Reserva la cabecera y el contacto sin excluir secciones por un enlace al final."""
    lines = text.split("\n")
    starts = [
        i for i, line in enumerate(lines) if classify_heading(line.partition(":")[0])
    ]
    if not starts:
        # Si no hay encabezados, conserva la primera línea de identificación.
        starts = [1] if len(lines) > 1 else [0]
    blocks = {}
    sections = []
    if starts[0]:
        blocks[1] = "\n".join(lines[:starts[0]])
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        label = lines[start].partition(":")[0]
        if classify_heading(label) and _CONTACT.search(strip_accents(label)):
            blocks[start + 1] = "\n".join(lines[start:end])
            continue
        # Los datos privados conservan su posición y nunca son referencias válidas.
        contacts = [i for i in range(start, end) if _CONTACT.search(strip_accents(lines[i]))]
        cursor = start
        for boundary in contacts + [end]:
            if cursor < boundary:
                body = "\n".join(lines[cursor:boundary])
                blocks[cursor + 1] = body
                if body.strip() and not classify_heading(body.strip()):
                    sections.append({"source_line": cursor + 1, "original": body, "tipo": _kind(label)})
            if boundary < end:
                blocks[boundary + 1] = lines[boundary]
            cursor = boundary + 1
    return blocks, sections


def _alternative(original, keywords):
    """Resume expresiones y destaca solo listas inequívocas de tecnologías."""
    heading, _, body = original.partition("\n")
    label, _, inline = heading.partition(":")
    if classify_heading(label) == "habilidades":
        skills = [s.strip() for s in re.split(r"[,;|\n]", inline + "\n" + body) if s.strip()]
        if skills and all(s.casefold() in _SKILLS for s in skills):
            common = [s for s in skills if keywords.issuperset(tokenize_technical_text(s))]
            others = [s for s in skills if s not in common]
            if common:
                result = "Habilidades destacadas: " + ", ".join(common)
                if others:
                    result += "\nOtras habilidades: " + ", ".join(others)
                return result
    return re.sub(r"\bcon el (?:objetivo|fin) de\b", "para", original).replace(
        " por medio de ", " mediante "
    )


def _local(sections, offer):
    """Compara la oferta con todas las secciones en el mismo espacio TF-IDF."""
    blocks = [
        {"source_line": s["source_line"], "description": s["original"]}
        for s in sections
    ]
    ranking = rank_offers(offer, blocks)
    scores = {item.offer["source_line"]: item.raw_score for item in ranking.items}

    def relevance(section):
        # Mantén el perfil inicial y el orden original si hay empates.
        return section["tipo"] == "perfil", scores[section["source_line"]]

    keywords = set(tokenize_technical_text(offer))
    return [
        {"source_line": s["source_line"], "text": _alternative(s["original"], keywords)}
        for s in sorted(sections, key=relevance, reverse=True)
    ]


def _check_facts(adapted, original, evidence, profile):
    """Descarta contradicciones detectables antes del contraste semántico."""
    if _CONTACT.search(strip_accents(adapted)) or re.search(r"[\x00-\x08\x0b-\x1f]", adapted):
        raise gemini.InvalidProposal
    if _CERTIFICATE.search(adapted) and not _CERTIFICATE.search(evidence):
        raise gemini.InvalidProposal
    levels = set(_LEVEL.findall(strip_accents(adapted).casefold()))
    if levels - set(_LEVEL.findall(strip_accents(evidence).casefold())):
        raise gemini.InvalidProposal
    # El perfil puede resumir varias fuentes. En los empleos se conservan
    # también las fechas y las cifras originales de cada sección.
    numbers = Counter(_NUMBER.findall(adapted))
    if profile:
        if not numbers <= Counter(_NUMBER.findall(evidence)):
            raise gemini.InvalidProposal
    elif numbers != Counter(_NUMBER.findall(original)):
        raise gemini.InvalidProposal
    # REST ya se detecta en «API REST» y en «endpoints REST».
    added = set(detect_known_skills(adapted)) - set(detect_known_skills(evidence))
    if added - {"API REST"}:
        raise gemini.InvalidProposal


def _validate(proposal, sections):
    """Comprueba cobertura, procedencia y respaldo de todas las reformulaciones."""
    if not isinstance(proposal, dict) or not isinstance(proposal.get("sections"), list):
        raise gemini.InvalidProposal
    items = proposal["sections"]
    sources = {s["source_line"]: s for s in sections}
    pending = set(sources)
    can_add_profile = not any(s["tipo"] == "perfil" for s in sections)
    edits = []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) != {"source_line", "text", "reason", "evidence"}:
            raise gemini.InvalidProposal
        ref, adapted, reason, refs = (item[k] for k in ("source_line", "text", "reason", "evidence"))
        if type(ref) is not int or not isinstance(adapted, str):
            raise gemini.InvalidProposal
        if not isinstance(reason, str) or len(reason) > 500:
            raise gemini.InvalidProposal
        if ref == 0 and index == 0 and can_add_profile:
            original, kind = "", "perfil"
        elif ref in pending:
            pending.remove(ref)
            original, kind = sources[ref]["original"], sources[ref]["tipo"]
        else:
            raise gemini.InvalidProposal
        if kind == "literal" and adapted == "":
            adapted = item["text"] = original
            if refs == []:
                refs = item["evidence"] = [ref]
        if not isinstance(refs, list) or not refs or any(type(r) is not int or r not in sources for r in refs):
            raise gemini.InvalidProposal
        if len(set(refs)) != len(refs) or (ref and ref not in refs):
            raise gemini.InvalidProposal
        if kind not in {"perfil", "habilidades"} and refs != [ref]:
            raise gemini.InvalidProposal
        if original and adapted.split() == original.split():
            item["text"] = original
            continue
        if kind == "literal" or not adapted.strip() or not reason.strip():
            raise gemini.InvalidProposal
        if kind == "perfil":
            adapted = item["text"] = _profile_text(adapted, sections)
        evidence = [sources[r]["original"] for r in refs]
        _check_facts(adapted, original, "\n".join(evidence), kind == "perfil")
        edits.append({"source_line": ref, "originals": evidence, "proposed": adapted})
    if pending:
        raise gemini.InvalidProposal
    return items, edits


def _with_gemini(sections, offer, config, warnings):
    def request(operation, *args):
        try:
            return operation(*args, **config)
        except gemini.GeminiUnavailable as error:
            if error.status != 503 or config["model"] != "gemini-3.5-flash-lite":
                raise
            # Una sola alternativa del mismo proveedor ante saturación. Se
            # mantiene para la verificación sin repetir la adaptación.
            config["model"] = "gemini-3.1-flash-lite"
            warnings.append("Gemini 3.5 no estaba disponible. Se usó Gemini 3.1 Flash Lite.")
            return operation(*args, **config)

    proposal = request(gemini.propose, sections, offer)
    items, edits = _validate(proposal, sections)
    if not edits:
        return items
    rejected = request(gemini.verify, edits)
    if len(rejected) == len(edits):
        raise gemini.InvalidProposal
    if not rejected:
        return items

    # Nunca se guardan afirmaciones rechazadas ni sus explicaciones.
    accepted = []
    originals = {s["source_line"]: s["original"] for s in sections}
    for item in items:
        ref = item["source_line"]
        if ref not in rejected:
            accepted.append(item)
        elif ref == 0:
            warnings.append("Se omitió el nuevo perfil porque no se pudo justificar con tu CV.")
        else:
            warnings.append(
                f"Se conserva la sección de la línea {ref} del original porque no se pudo justificar su reformulación."
            )
            accepted.append({"source_line": ref, "text": originals[ref]})
    return accepted


def _assemble(blocks, sections, items):
    """Reincorpora los datos privados y calcula los rangos de la comparación."""
    shared = {s["source_line"] for s in sections}
    draft, changes = [], []
    if items[0]["source_line"] == 0:
        profile = items[0]
        items = items[1:]
    else:
        profile = None
    ordered = iter(items)
    for position, original in blocks.items():
        if position not in shared:
            draft.extend(original.split("\n"))
            continue
        if profile:
            lines = profile["text"].split("\n")
            changes.append({
                "source_line": profile["evidence"][0],
                "source_length": 0,
                "evidence_lines": profile["evidence"],
                "draft_line": len(draft) + 1,
                "draft_length": len(lines),
                "description": profile["reason"],
            })
            draft.extend(lines)
            profile = None
        item = next(ordered)
        ref, adapted = item["source_line"], item["text"]
        source = blocks[ref]
        reasons = []
        if ref != position:
            heading = source.split("\n", 1)[0].partition(":")[0]
            if ref > position:
                reasons.append(f"Se adelanta «{heading}» por su relación con el puesto.")
            else:
                reasons.append(f"«{heading}» pasa después de las secciones prioritarias.")
        if source != adapted:
            if "reason" in item:
                reasons.append(item["reason"])
            elif adapted.startswith("Habilidades destacadas:"):
                reasons.append("Se agrupan primero las habilidades que aparecen en la oferta.")
            else:
                reasons.append("Se acortan expresiones de finalidad o de medio.")
        if reasons:
            changes.append({
                "source_line": ref,
                "source_length": source.count("\n") + 1,
                "evidence_lines": item.get("evidence", [ref]),
                "draft_line": len(draft) + 1,
                "draft_length": adapted.count("\n") + 1,
                "description": " ".join(reasons),
            })
        draft.extend(adapted.split("\n"))
    return "\n".join(draft), changes


def adapt(text, offer, *, method, api_key, model, timeout):
    blocks, sections = _blocks(text)
    if not sections:
        return text, [], ["No se encontraron secciones de texto que se puedan adaptar."]
    warnings = []
    if method == "local":
        items = _local(sections, offer)
    else:
        config = {"api_key": api_key, "model": model, "timeout": timeout}
        items = _with_gemini(sections, offer, config, warnings)
    draft, changes = _assemble(blocks, sections, items)
    return draft, changes, warnings
