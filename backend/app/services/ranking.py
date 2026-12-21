"""Clasificación de ofertas mediante TF-IDF y similitud del coseno.

Reglas de diseño (sin dependencias de Flask):
- Ajusta un único `TfidfVectorizer` (unigramas y bigramas) sobre el CV y las ofertas.
- Conserva tecnologías como `C++`, `C#`, `.NET`, `Node.js`, `CI/CD` y `TCP/IP`.
- Filtra palabras vacías gramaticales y de relleno editorial de ofertas.
- Prioriza competencias técnicas y frases clave en `matched_terms` y `missing_terms`.
- Ordena usando la similitud sin redondear y con desempate determinista.
- Detecta vocabulario vacío o insuficiente y devuelve «Sin datos suficientes».
"""

from dataclasses import dataclass
import re
from typing import Iterable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .offers_common import KNOWN_SKILLS, strip_accents

RANKING_DISCLAIMER = (
    "El encaje mide la similitud textual (TF-IDF) entre tu CV y la oferta; "
    "un porcentaje alto no equivale a probabilidad de contratación y una palabra "
    "ausente no demuestra que carezcas de esa habilidad."
)
INSUFFICIENT_DATA_MESSAGE = "Sin datos suficientes"

# Reconoce acrónimos con barra (ci/cd, tcp/ip), tokens con prefijo de punto (.net),
# sufijos técnicos (c++, c#) o identificadores compuestos (node.js, scikit-learn).
_TOKEN_RE = re.compile(
    r"(?i)(?:ci/cd|tcp/ip|\.[a-z0-9][a-z0-9_]*|[a-z0-9]+(?:[+#]+|(?:[.-][a-z0-9]+)+)?)"
)

_STOPWORDS = frozenset(
    {
        # Español gramatical
        "a", "al", "algo", "algunas", "algunos", "ante", "asi", "aun", "bajo",
        "bien", "cada", "casi", "como", "con", "contra", "cual", "cuando", "de",
        "del", "desde", "donde", "dos", "el", "ella", "ellas", "ellos", "en",
        "entre", "era", "es", "esa", "esas", "ese", "eso", "esos", "esta",
        "estan", "estas", "este", "esto", "estos", "fue", "ha", "hacia", "han",
        "hasta", "hay", "la", "las", "le", "les", "lo", "los", "mas", "me",
        "mi", "mis", "mismo", "muy", "ni", "no", "nos", "nuestro", "nuestra",
        "o", "os", "otra", "otras", "otro", "otros", "para", "pero", "por",
        "porque", "que", "quien", "se", "sea", "segun", "ser", "si", "sin",
        "sobre", "sois", "somos", "son", "soy", "su", "sus", "tambien", "te",
        "tener", "tiene", "tienen", "todo", "todos", "tu", "tus", "un", "una",
        "unas", "uno", "unos", "y", "ya",
        # Relleno editorial frecuente en ofertas de empleo
        "administracion", "analitica", "ano", "anos", "automatizacion", "b2b",
        "buscamos", "busqueda", "campana", "campanas", "candidata", "candidato",
        "cliente", "clientes", "conocimiento", "conocimientos", "construccion",
        "contenido", "contenidos", "despliegue", "empresa", "empresas",
        "empresariales", "entorno", "equipo", "equipos", "estable", "estables",
        "evolucion", "experiencia", "funcion", "funciones", "gestion",
        "incorporacion", "mantener", "mantenimiento", "metodologia", "nivel",
        "ofrecemos", "participa", "participar", "persona", "personas",
        "posicionamiento", "proyecto", "proyectos", "puesto", "puestos",
        "redaccion", "requisito", "requisitos", "solucion", "soluciones",
        "tiempo", "trabajar", "trabajo", "utilidad", "utilidades", "valora",
        "valorable", "valoramos",
        # Inglés frecuente en ofertas tech
        "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
        "it", "of", "on", "or", "that", "the", "this", "to", "with", "you",
    }
)

_CANONICAL_DISPLAY: dict[str, str] = {
    strip_accents(skill).lower(): skill for skill in KNOWN_SKILLS
}
_CANONICAL_DISPLAY.update(
    {
        "full stack": "Full Stack",
        "marketing digital": "Marketing Digital",
        "redes sociales": "Redes Sociales",
        "microservicios": "Microservicios",
        # Competencias frecuentes en ofertas que no son una herramienta concreta.
        # Solo se usan para los chips: no cuentan como habilidades del CV.
        "ia": "IA",
        "ia generativa": "IA Generativa",
        "inteligencia artificial": "Inteligencia Artificial",
        "machine learning": "Machine Learning",
        "deep learning": "Deep Learning",
        "llm": "LLM",
        "llms": "LLMs",
        "nlp": "NLP",
        "cloud": "Cloud",
        "devops": "DevOps",
        "testing": "Testing",
        "kafka": "Kafka",
        "spark": "Spark",
        "ciberseguridad": "Ciberseguridad",
    }
)

_KNOWN_BIGRAMS = frozenset(
    term for term in _CANONICAL_DISPLAY if " " in term
)

_PRIORITY_TERMS = frozenset(
    set(_CANONICAL_DISPLAY.keys())
    | {"backend", "frontend", "web", "redes", "sistemas", "datos", "apis"}
)


@dataclass(frozen=True)
class RankedOffer:
    """Resultado de clasificación para una oferta concreta."""

    offer: object
    score: float | None
    raw_score: float
    matched_terms: list[str]
    missing_terms: list[str]


@dataclass(frozen=True)
class RankingResult:
    """Conjunto ordenado de ofertas y estado del vocabulario."""

    items: list[RankedOffer]
    insufficient_data: bool
    message: str | None = None


# Sinónimos que cuentan como la misma competencia en las sugerencias.
_COMPETENCY_ALIASES = {"inteligencia artificial": "ia", "llms": "llm"}


def competencies_in_order(text: str) -> list[str]:
    """Competencias reconocidas del texto, en orden de aparición y sin repetir.

    Usa el mismo vocabulario que los chips. Si aparece una pareja reconocida
    («spring boot», «api rest»), se omiten sus palabras sueltas («spring», «rest»).
    """
    tokens = tokenize_technical_text(text)
    found: list[str] = []
    for index, token in enumerate(tokens):
        candidates = [token]
        if index + 1 < len(tokens):
            candidates.insert(0, f"{token} {tokens[index + 1]}")
        for term in candidates:
            if term not in _CANONICAL_DISPLAY:
                continue
            term = _COMPETENCY_ALIASES.get(term, term)
            if term not in found:
                found.append(term)
    covered = {word for term in found if " " in term for word in term.split()}
    return [term for term in found if " " in term or term not in covered]


def detect_competencies(text: str) -> set[str]:
    """Todas las competencias reconocidas del texto, palabras sueltas incluidas."""
    tokens = tokenize_technical_text(text)
    grams = set(tokens) | {f"{a} {b}" for a, b in zip(tokens, tokens[1:])}
    return {_COMPETENCY_ALIASES.get(gram, gram) for gram in grams if gram in _CANONICAL_DISPLAY}


def competency_label(term: str) -> str:
    """Forma legible de una competencia normalizada: «spring boot» -> «Spring Boot»."""
    return _CANONICAL_DISPLAY.get(term, term)


def tokenize_technical_text(text: str) -> list[str]:
    """Tokeniza preservando tecnologías como C++, C#, .NET, Node.js y CI/CD."""
    if not text:
        return []
    folded = strip_accents(text).lower()
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(folded):
        if raw in _STOPWORDS:
            continue
        if raw.isdigit():
            continue
        # Conservamos tokens con al menos 2 caracteres o una letra (p. ej. "c", "r").
        if len(raw) == 1 and not raw.isalpha():
            continue
        tokens.append(raw)
    return tokens


def _collect_display_forms(texts: Iterable[str]) -> dict[str, str]:
    """Guarda una forma legible para cada token normalizado (p. ej. C++, .NET, CI/CD)."""
    display: dict[str, str] = dict(_CANONICAL_DISPLAY)
    for text in texts:
        if not text:
            continue
        for surface in _TOKEN_RE.findall(text):
            folded = strip_accents(surface).lower()
            if folded in _STOPWORDS or folded.isdigit():
                continue
            existing = display.get(folded)
            if existing is None or (existing.islower() and not surface.islower()):
                display[folded] = surface
    return display


def _offer_text(offer: object) -> str:
    if isinstance(offer, dict):
        title = offer.get("title", "")
        description = offer.get("description", "")
    else:
        title = getattr(offer, "title", "")
        description = getattr(offer, "description", "")
    return f"{title or ''} {description or ''}".strip()


def _offer_sort_tiebreaker(offer: object) -> tuple[str, str, str, str]:
    if isinstance(offer, dict):
        title = str(offer.get("title", "")).lower()
        company = str(offer.get("company", "")).lower()
        source = str(offer.get("source", "")).lower()
        external_id = str(offer.get("external_id", ""))
    else:
        title = str(getattr(offer, "title", "")).lower()
        company = str(getattr(offer, "company", "")).lower()
        source = str(getattr(offer, "source", "")).lower()
        external_id = str(getattr(offer, "external_id", ""))
    return (title, company, source, external_id)


def _format_label(token: str, display_forms: dict[str, str]) -> str:
    if token in display_forms:
        return display_forms[token]
    if " " in token:
        return " ".join(display_forms.get(part, part) for part in token.split())
    return token


def _is_valid_chip_term(token: str, folded_offer_text: str) -> bool:
    if " " not in token:
        return True
    # Mostramos bigramas en los chips solo si son frases conocidas y aparecen juntas.
    return token in _KNOWN_BIGRAMS and token in folded_offer_text


def _select_chips(
    candidates: list[tuple[str, float]],
    display_forms: dict[str, str],
    folded_offer_text: str,
    max_terms: int,
) -> list[str]:
    # Solo competencias reconocidas. El TF-IDF da mucho peso a palabras raras en
    # la búsqueda («flexible», «grandes»), pero rareza no significa relevancia,
    # y mostrarlas como «No detectados en el CV» sugeriría una carencia falsa.
    # La puntuación sigue usando todas las palabras.
    valid = [
        (token, weight)
        for token, weight in candidates
        if token in _PRIORITY_TERMS and _is_valid_chip_term(token, folded_offer_text)
    ]
    # Priorizamos competencias técnicas/frases clave y después mayor peso TF-IDF.
    valid.sort(
        key=lambda pair: (
            0 if pair[0] in _PRIORITY_TERMS else 1,
            0 if " " in pair[0] else 1,
            -pair[1],
            pair[0],
        )
    )

    covered_unigrams: set[str] = set()
    chosen_tokens: list[str] = []

    for token, _weight in valid:
        if " " in token:
            chosen_tokens.append(token)
            covered_unigrams.update(token.split())
            if len(chosen_tokens) >= max_terms:
                break

    if len(chosen_tokens) < max_terms:
        for token, _weight in valid:
            if " " in token or token in covered_unigrams:
                continue
            chosen_tokens.append(token)
            if len(chosen_tokens) >= max_terms:
                break

    # Reordenamos el subconjunto elegido respetando prioridad técnica y peso.
    weight_by_token = dict(valid)
    chosen_tokens.sort(
        key=lambda tok: (
            0 if tok in _PRIORITY_TERMS else 1,
            -weight_by_token.get(tok, 0.0),
            tok,
        )
    )
    return [_format_label(tok, display_forms) for tok in chosen_tokens]


def rank_offers(
    cv_text: str,
    offers: list[object],
    *,
    max_terms: int = 8,
) -> RankingResult:
    """Clasifica ofertas respecto a un CV usando un único TfidfVectorizer."""
    offer_list = list(offers)
    if not offer_list:
        return RankingResult(items=[], insufficient_data=False)

    cv_tokens = tokenize_technical_text(cv_text or "")
    offer_texts = [_offer_text(offer) for offer in offer_list]

    if not cv_tokens:
        items = [
            RankedOffer(
                offer=offer,
                score=None,
                raw_score=0.0,
                matched_terms=[],
                missing_terms=[],
            )
            for offer in offer_list
        ]
        items.sort(key=lambda item: _offer_sort_tiebreaker(item.offer))
        return RankingResult(
            items=items,
            insufficient_data=True,
            message=INSUFFICIENT_DATA_MESSAGE,
        )

    corpus = [cv_text or "", *offer_texts]
    vectorizer = TfidfVectorizer(
        tokenizer=tokenize_technical_text,
        preprocessor=None,
        token_pattern=None,
        lowercase=False,
        ngram_range=(1, 2),
    )

    try:
        matrix = vectorizer.fit_transform(corpus)
    except ValueError:
        items = [
            RankedOffer(
                offer=offer,
                score=None,
                raw_score=0.0,
                matched_terms=[],
                missing_terms=[],
            )
            for offer in offer_list
        ]
        items.sort(key=lambda item: _offer_sort_tiebreaker(item.offer))
        return RankingResult(
            items=items,
            insufficient_data=True,
            message=INSUFFICIENT_DATA_MESSAGE,
        )

    feature_names = vectorizer.get_feature_names_out()
    cv_vec = matrix[0:1]
    if matrix.shape[1] == 0 or cv_vec.nnz == 0:
        items = [
            RankedOffer(
                offer=offer,
                score=None,
                raw_score=0.0,
                matched_terms=[],
                missing_terms=[],
            )
            for offer in offer_list
        ]
        items.sort(key=lambda item: _offer_sort_tiebreaker(item.offer))
        return RankingResult(
            items=items,
            insufficient_data=True,
            message=INSUFFICIENT_DATA_MESSAGE,
        )

    offer_matrix = matrix[1:]
    similarities = cosine_similarity(cv_vec, offer_matrix)[0]
    cv_term_indices = set(cv_vec.indices.tolist())
    display_forms = _collect_display_forms(corpus)

    ranked_items: list[RankedOffer] = []
    for idx, offer in enumerate(offer_list):
        raw_score = float(similarities[idx]) * 100.0
        if np.isnan(raw_score):
            raw_score = 0.0
        display_score = round(raw_score, 1)

        row = offer_matrix[idx]
        matched_candidates: list[tuple[str, float]] = []
        missing_candidates: list[tuple[str, float]] = []

        for feat_idx, weight in zip(row.indices.tolist(), row.data.tolist()):
            token = feature_names[feat_idx]
            if feat_idx in cv_term_indices:
                matched_candidates.append((token, float(weight)))
            else:
                missing_candidates.append((token, float(weight)))

        folded_offer = re.sub(r"\s+", " ", strip_accents(offer_texts[idx]).lower())
        matched_terms = _select_chips(
            matched_candidates, display_forms, folded_offer, max_terms
        )
        missing_terms = _select_chips(
            missing_candidates, display_forms, folded_offer, max_terms
        )

        ranked_items.append(
            RankedOffer(
                offer=offer,
                score=display_score,
                raw_score=raw_score,
                matched_terms=matched_terms,
                missing_terms=missing_terms,
            )
        )

    # Ordena por valor sin redondear a pantalla (tolerando ruido IEEE-754 ~1e-15) y desempate estable.
    ranked_items.sort(
        key=lambda item: (-round(item.raw_score, 9), *_offer_sort_tiebreaker(item.offer))
    )
    return RankingResult(items=ranked_items, insufficient_data=False)
