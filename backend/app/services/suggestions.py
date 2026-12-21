"""Sugerencias en lenguaje natural para mejorar el CV frente a una oferta.

Las sugerencias no modifican el CV: se dirigen a la persona, que es la única
que sabe si tiene una competencia. Así se respeta la regla de no añadir nada
sin respaldo y, a la vez, se le ayuda a decidir qué destacar o qué aprender.

Usan el mismo vocabulario de competencias reconocidas que los chips del
ranking, de modo que «flexible» o «grandes» nunca se sugieren.
"""

from collections import Counter

from .adaptation import section_texts
from .ranking import competencies_in_order, competency_label, detect_competencies

# Cuántas competencias se citan como mucho en cada sugerencia.
MAX_TERMS = {"falta": 6, "solo_habilidades": 4, "perfil": 3}
MAX_DEMAND_ITEMS = 8

FALTA = "falta"
SOLO_HABILIDADES = "solo_habilidades"
PERFIL = "perfil"


def _terms_by_kind(cv_text: str) -> dict[str, set[str]]:
    """Competencias encontradas en cada tipo de sección del CV."""
    by_kind: dict[str, set[str]] = {}
    for kind, text in section_texts(cv_text):
        by_kind.setdefault(kind, set()).update(detect_competencies(text))
    return by_kind


def _join(labels: list[str], conjunction: str = "y") -> str:
    """«A», «A y B», «A, B y C» (o «A ni B» tras una negación)."""
    if len(labels) == 1:
        return labels[0]
    return f"{', '.join(labels[:-1])} {conjunction} {labels[-1]}"


def _message(kind: str, labels: list[str]) -> str:
    names = _join(labels)
    one = len(labels) == 1
    if kind == FALTA:
        if one:
            return (
                f"La oferta menciona {names} y no aparece en tu CV. Si tienes experiencia "
                f"con {names}, añádela indicando en qué proyecto o trabajo. Si no, "
                f"plantéate aprenderlo para optar a más puestos como este."
            )
        return (
            f"La oferta menciona {names}, que no aparecen en tu CV. Si tienes experiencia "
            "con alguna, añádela indicando en qué proyecto o trabajo. Las que no domines "
            "son buenas candidatas para aprender y optar a más puestos como este."
        )
    if kind == SOLO_HABILIDADES:
        if one:
            return (
                f"{names} coincide con la oferta, pero solo figura en tu lista de habilidades. "
                f"Si has trabajado con {names} en algún proyecto o empleo, cuéntalo en esa "
                "sección: demuestra experiencia práctica."
            )
        return (
            f"{names} coinciden con la oferta, pero solo figuran en tu lista de habilidades. "
            "Si las has usado en algún proyecto o empleo, cuéntalo en esa sección: "
            "demuestra experiencia práctica."
        )
    verb = "aparece" if one else "aparecen"
    return (
        f"Tu perfil no menciona {_join(labels, 'ni')}, que pide la oferta y {verb} en tu experiencia. "
        f"{'Nómbralo' if one else 'Nómbralas'} en las primeras líneas: el perfil es lo "
        "primero que se lee."
    )


def build(cv_text: str, offer_text: str) -> list[dict]:
    """Sugerencias para una oferta, de más a menos importante.

    Como mucho una de cada tipo, y cada una con su lista de competencias:
    1. Competencias de la oferta que no aparecen en el CV.
    2. Competencias que coinciden pero solo están en la lista de habilidades.
    3. Competencias de la experiencia que el perfil no menciona.
    """
    cv_terms = detect_competencies(cv_text)
    by_kind = _terms_by_kind(cv_text)
    skills_list = by_kind.get("habilidades", set())
    outside_skills = set().union(
        *(terms for kind, terms in by_kind.items() if kind != "habilidades")
    )
    practice = by_kind.get("experiencia", set()) | by_kind.get("proyectos", set())

    groups: dict[str, list[str]] = {FALTA: [], SOLO_HABILIDADES: [], PERFIL: []}
    for term in competencies_in_order(offer_text):
        if term not in cv_terms:
            groups[FALTA].append(term)
        elif term in skills_list and term not in outside_skills:
            groups[SOLO_HABILIDADES].append(term)
        elif "perfil" in by_kind and term in practice and term not in by_kind["perfil"]:
            groups[PERFIL].append(term)

    result = []
    for kind, terms in groups.items():
        if terms:
            labels = [competency_label(term) for term in terms[: MAX_TERMS[kind]]]
            result.append({"tipo": kind, "terminos": labels, "mensaje": _message(kind, labels)})
    return result


def search_demand(cv_text: str, offer_texts: list[str]) -> dict:
    """Competencias que faltan en el CV, contadas sobre todas las ofertas de la búsqueda.

    Sirve para dar fundamento a «merece la pena aprenderlo»: no es lo mismo
    que una competencia aparezca en 1 oferta que en 7 de 10.
    """
    cv_terms = detect_competencies(cv_text)
    counts: Counter[str] = Counter()
    first_seen: dict[str, int] = {}
    for text in offer_texts:
        for term in competencies_in_order(text):
            if term not in cv_terms:
                counts[term] += 1
                first_seen.setdefault(term, len(first_seen))
    ranked = sorted(counts, key=lambda term: (-counts[term], first_seen[term]))
    return {
        "total_ofertas": len(offer_texts),
        "competencias": [
            {"termino": competency_label(term), "ofertas": counts[term]}
            for term in ranked[:MAX_DEMAND_ITEMS]
        ],
    }
