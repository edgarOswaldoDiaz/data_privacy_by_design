
"""
CITATION VALIDATOR - RAG LEGALIDAD

Valida las referencias normativas mencionadas en una respuesta
contra los artículos y documentos recuperados por ChromaDB.

Características:
- Normalización de texto y eliminación de acentos.
- Detección de normativas mediante alias.
- Extracción de referencias a artículos.
- Asociación individual de artículos y normativas.
- Soporte para consultas multifuente.
- Detección de referencias inexistentes.
- Detección de citas ambiguas.
- Reporte estructurado de validación.

IMPORTANTE:
Este módulo valida la correspondencia de las citas con las
fuentes recuperadas. No certifica la interpretación jurídica
ni la fidelidad semántica de la respuesta.
"""

import re
import unicodedata


# ============================================================
# 1. NORMALIZACIÓN DE TEXTO
# ============================================================

def normalize_text(text: str) -> str:
    """
    Convierte el texto a minúsculas, elimina acentos
    y normaliza los espacios.
    """

    text = str(text or "").lower()

    text = unicodedata.normalize(
        "NFKD",
        text
    )

    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char)
    )

    return re.sub(
        r"\s+",
        " ",
        text
    ).strip()


# ============================================================
# 2. CATÁLOGO DE ALIAS NORMATIVOS
# ============================================================

FRAMEWORK_ALIASES = {

    "LFPDPPP": [
        "lfpdppp",
        "ley federal de proteccion de datos personales",
    ],

    "LGPDPPSO": [
        "lgpdppso",
        "ley general de proteccion de datos personales "
        "en posesion de sujetos obligados",
    ],

    "RGPD": [
        "rgpd",
        "gdpr",
        "reglamento general de proteccion de datos",
    ],

    "EU AI Act": [
        "eu ai act",
        "ai act",
        "reglamento europeo de inteligencia artificial",
        "reglamento de inteligencia artificial de la union europea",
    ],

    "OWASP": [
        "owasp",
        "owasp top 10",
    ],

    "OECD": [
        "oecd",
        "ocde",
    ],

    "NIST AI 600-1": [
        "nist ai 600-1",
        "nist ai 600 1",
    ],

    "NIST AI RMF 1.0": [
        "nist ai rmf",
        "ai risk management framework",
    ],

    "NIST Privacy Framework": [
        "nist privacy framework",
    ],
}


# ============================================================
# 3. IDENTIFICAR NORMATIVAS EN UN TEXTO
# ============================================================

def detect_frameworks(text: str) -> list[str]:
    """
    Identifica las normativas mencionadas en un texto.
    """

    normalized = normalize_text(text)

    detected = []

    for framework, aliases in FRAMEWORK_ALIASES.items():

        for alias in aliases:

            normalized_alias = normalize_text(alias)

            if not normalized_alias:
                continue

            pattern = (
                r"(?<!\w)"
                + re.escape(normalized_alias)
                + r"(?!\w)"
            )

            if re.search(
                pattern,
                normalized
            ):

                detected.append(framework)

                break

    return detected


# ============================================================
# 4. LOCALIZAR MENCIONES DE NORMATIVAS
# ============================================================

def find_framework_mentions(text: str) -> list[dict]:
    """
    Obtiene todas las menciones de normativas y sus posiciones.

    Las posiciones se calculan sobre el texto normalizado
    para mantener consistencia con la extracción de artículos.
    """

    normalized = normalize_text(text)

    mentions = []

    for framework, aliases in FRAMEWORK_ALIASES.items():

        for alias in aliases:

            normalized_alias = normalize_text(alias)

            if not normalized_alias:
                continue

            pattern = (
                r"(?<!\w)"
                + re.escape(normalized_alias)
                + r"(?!\w)"
            )

            for match in re.finditer(
                pattern,
                normalized
            ):

                mentions.append({

                    "framework": framework,

                    "position": match.start(),

                    "end": match.end(),

                    "alias": alias,

                })

    mentions.sort(
        key=lambda item: item["position"]
    )

    return mentions


# ============================================================
# 5. ASOCIAR ARTÍCULO CON NORMATIVA
# ============================================================

def associate_framework(
    article_position: int,
    article_end: int,
    previous_article_end: int,
    next_article_start: int,
    mentions: list[dict],
    max_distance: int = 120
) -> dict:
    """Asocia el artículo con la mención normativa más cercana.

    En caso de empate exacto entre una mención anterior y otra posterior,
    prefiere la anterior. Esto resuelve formatos estructurados como:
        LFPDPPP
Artículo 5
LGPDPPSO
Artículo 10
    La mención posterior suele ser el encabezado de la siguiente sección.
    Si solo existe una mención posterior ("Artículo 5 de la LFPDPPP"),
    se conserva esa asociación.
    """

    candidates = []

    for mention in mentions:
        if (
            mention["end"] <= article_position
            and mention["position"] >= previous_article_end
        ):
            distance = article_position - mention["end"]
            if distance <= max_distance:
                candidates.append({
                    "framework": mention["framework"],
                    "distance": distance,
                    "direction": "preceding",
                    "position": mention["position"],
                    "end": mention["end"],
                })

        if (
            mention["position"] >= article_end
            and mention["position"] < next_article_start
        ):
            distance = mention["position"] - article_end
            if distance <= max_distance:
                candidates.append({
                    "framework": mention["framework"],
                    "distance": distance,
                    "direction": "following",
                    "position": mention["position"],
                    "end": mention["end"],
                })

    if not candidates:
        nearest = []
    else:
        min_distance = min(item["distance"] for item in candidates)
        nearest_candidates = [
            item for item in candidates
            if item["distance"] == min_distance
        ]

        preceding = [
            item for item in nearest_candidates
            if item["direction"] == "preceding"
        ]

        # Desempate: la normativa que aparece inmediatamente antes
        # del artículo suele ser el encabezado de ese artículo.
        nearest = preceding if preceding else nearest_candidates

    frameworks = list(dict.fromkeys(
        item["framework"] for item in nearest
    ))

    return {
        "frameworks": frameworks,
        "ambiguous": len(frameworks) > 1,
        "candidates": frameworks,
    }


# ============================================================
# 6. EXTRAER REFERENCIAS A ARTÍCULOS
# ============================================================

def _extract_block_references(
    text: str
) -> list[dict]:
    """
    Extrae referencias como:

    - Artículo 5 de la LFPDPPP.
    - Artículo 2 del RGPD.
    - LFPDPPP, artículo 5.
    - RGPD, artículo 2.

    También permite identificar varias referencias
    dentro de una misma oración.
    """

    normalized = normalize_text(text)

    mentions = find_framework_mentions(
        normalized
    )

    pattern = (
        r"\b(?:articulos?|arts?\.?)\s*"
        r"(\d+[a-z]?)\b(?:\s*(?:[-–—]|a|al)\s*(\d+)\b)?"
    )

    matches = list(
        re.finditer(
            pattern,
            normalized,
            re.IGNORECASE
        )
    )

    references = []

    for index, match in enumerate(matches):

        article = match.group(1).lower()

        article_start = match.start()

        article_end = match.end()

        # Límite de la referencia anterior.
        previous_article_end = (

            matches[index - 1].end()

            if index > 0

            else 0

        )

        # Límite de la siguiente referencia.
        next_article_start = (

            matches[index + 1].start()

            if index + 1 < len(matches)

            else len(normalized)

        )

        association = associate_framework(

            article_position=article_start,

            article_end=article_end,

            previous_article_end=previous_article_end,

            next_article_start=next_article_start,

            mentions=mentions,

        )

        context_start = max(
            0,
            article_start - 120
        )

        context_end = min(
            len(normalized),
            article_end + 120
        )

        references.append({

            "article": article,

            "position": article_start,

            "context": normalized[
                context_start:context_end
            ],

            "frameworks": association["frameworks"],

            "ambiguous": association["ambiguous"],

            "candidates": association["candidates"],

        })

    expanded = []
    for ref, match in zip(references, matches):
        end = match.group(2)
        if end and ref["article"].isdigit():
            start = int(ref["article"])
            stop = int(end)
            if start <= stop <= start + 200:
                expanded.extend({**ref, "article": str(n)} for n in range(start, stop + 1))
            else:
                expanded.extend([ref, {**ref, "article": end, "ambiguous": True}])
        else:
            expanded.append(ref)
    return expanded


def extract_article_references(text: str) -> list[dict]:
    """Preserva filas de tablas y elementos de listas antes de normalizar."""
    blocks = []
    pending = []
    def flush():
        if pending:
            blocks.append("\n".join(pending))
            pending.clear()
    for line in str(text or "").splitlines():
        if not line.strip():
            flush()
        elif line.strip().startswith("|"):
            flush()
            blocks.append(line)
        elif re.match(r"^\s*(?:[-+*]\s+|\d+[.)]\s+)", line):
            flush()
            pending.append(line)
        else:
            pending.append(line)
    flush()
    result = []
    offset = 0
    for block in blocks:
        for ref in _extract_block_references(block):
            ref["position"] += offset
            result.append(ref)
        offset += len(normalize_text(block)) + 1
    return result


# ============================================================
# 7. NORMALIZAR FUENTES RECUPERADAS
# ============================================================

def normalize_sources(
    sources: list[dict]
) -> list[dict]:
    """
    Estandariza las fuentes recibidas desde rag.py.
    """

    normalized = []

    for source in sources:

        framework = str(
            source.get("framework") or ""
        ).strip()

        article = source.get("article")

        if not framework or article is None:
            continue

        normalized.append({

            "framework": framework,

            "article": str(
                article
            ).lower().strip(),

            "source": source.get(
                "source",
                "Documento sin identificar"
            ),

            "jurisdiction": source.get(
                "jurisdiction",
                "No determinada"
            ),

            "origin": source.get(
                "origin",
                "No especificado"
            ),

        })

    return normalized


# ============================================================
# 8. ELIMINAR REFERENCIAS DUPLICADAS
# ============================================================

def unique_references(
    items: list[dict]
) -> list[dict]:
    """
    Elimina referencias duplicadas conservando su orden.
    """

    seen = set()

    result = []

    for item in items:

        key = (

            item.get("framework"),

            item.get("article"),

        )

        if key not in seen:

            seen.add(key)

            result.append(item)

    return result


# ============================================================
# 9. VALIDAR REFERENCIAS
# ============================================================

def validate_citations(
    answer: str,
    sources: list[dict],
    question: str = "",
    context: str = ""
) -> dict:
    """
    Valida las referencias normativas de una respuesta
    contra las fuentes recuperadas.

    Una referencia validada significa que la combinación
    normativa-artículo existe entre las fuentes recibidas.

    No certifica la fidelidad semántica de la respuesta.
    """

    # --------------------------------------------------------
    # 9.1 Validar respuesta vacía
    # --------------------------------------------------------

    if not answer or not answer.strip():

        return {

            "valid": False,

            "status": "respuesta_vacia",

            "references": [],

            "invalid_references": [],

            "warnings": [],

            "errors": [
                "No existe una respuesta para validar."
            ],

            "summary": {

                "total_referencias": 0,

                "referencias_validas": 0,

                "referencias_no_validadas": 0,

                "advertencias": 0,

            },

        }

    normalized_sources = normalize_sources(
        sources
    )

    references = extract_article_references(
        answer
    )

    valid_references = []

    invalid_references = []

    warnings = []

    # --------------------------------------------------------
    # 9.2 Validar cada referencia
    # --------------------------------------------------------

    for reference in references:

        article = reference["article"]

        frameworks = reference["frameworks"]

        # ----------------------------------------------------
        # Referencia ambigua
        # ----------------------------------------------------

        if reference["ambiguous"]:

            warnings.append({

                "article": article,

                "message": (
                    "La referencia tiene más de una "
                    "normativa igualmente cercana."
                ),

                "candidates": reference["candidates"],

            })

            continue

        # ----------------------------------------------------
        # Inferencia controlada
        # ----------------------------------------------------

        if not frameworks:

            available_frameworks = list(dict.fromkeys(

                source["framework"]

                for source in normalized_sources

            ))

            # Inferir únicamente si las fuentes corresponden
            # a una sola normativa.
            if len(available_frameworks) == 1:

                frameworks = available_frameworks

            else:

                warnings.append({

                    "article": article,

                    "message": (
                        "No fue posible identificar "
                        "la normativa asociada a esta cita."
                    ),

                })

                continue

        # ----------------------------------------------------
        # Comparar con fuentes recuperadas
        # ----------------------------------------------------

        for framework in frameworks:

            matching_sources = [

                source

                for source in normalized_sources

                if (

                    source["framework"] == framework

                    and source["article"] == article

                )

            ]

            if matching_sources:

                valid_references.append({

                    "framework": framework,

                    "article": article,

                    "sources": matching_sources,

                    "status": "validada",

                })

            else:

                invalid_references.append({

                    "framework": framework,

                    "article": article,

                    "status": "no_encontrada",

                    "message": (
                        "La referencia no pudo comprobarse "
                        "en las fuentes recuperadas."
                    ),

                })

    # Referencias cruzadas: solo remisiones expresas en el contexto enviado.
    # No equivalen a la recuperación del artículo remitido.
    cross_references = []
    for ref in invalid_references[:]:
        for block in re.split(r"(?=\[EVIDENCIA \d+\])", context):
            header, sep, body = block.partition("Contenido:\n")
            if not sep:
                continue
            framework_match = re.search(r"^Normativa: (.+)$", header, re.M)
            article_match = re.search(r"^Artículo: (.+)$", header, re.M)
            if not framework_match or not article_match:
                continue
            if framework_match.group(1).strip() != ref["framework"]:
                continue
            # Solo remisiones internas explícitas; no inferir por número aislado.
            pattern = r"\barticulo\s+" + re.escape(ref["article"]) + r"\s+(?:del presente reglamento|de la presente ley|del presente ordenamiento)\b"
            # También reconoce la remisión posesiva cuando el antecedente
            # inmediato identifica expresamente el mismo ordenamiento.
            possessive = (
                r"\b(?:presente reglamento|presente ley|presente ordenamiento)"
                r"\s+de conformidad con su articulo\s+"
                + re.escape(ref["article"]) + r"\b"
            )
            normalized_body = normalize_text(body)
            # RGPD 25.3: remisión expresa a la certificación del artículo 42.
            # Exigir fuente oficial, artículo de origen y frase específica.
            certification = (
                ref["framework"] == "RGPD"
                and article_match.group(1).strip() == "25"
                and ref["article"] == "42"
                and re.search(r"^Origen: fuentes_oficiales\s*$", header, re.M)
                and re.search(r"\bmecanismo\s+de\s+certificacion\s+aprobado\s+(?:a\s+tenor\s+del|con\s+arreglo\s+al)\s+articulo\s+42\b", normalized_body)
            )
            if re.search(pattern, normalized_body) or re.search(possessive, normalized_body) or certification:
                parents = [x for x in normalized_sources if x["framework"] == ref["framework"] and x["article"] == article_match.group(1).strip()]
                if not parents:
                    continue
                cross_references.append({**ref, "status": "remision_documentada", "sources": parents, "message": "Remisión expresa; contenido del artículo remitido no verificado."})
                invalid_references.remove(ref)
                break
    # --------------------------------------------------------
    # 9.3 Eliminar duplicados
    # --------------------------------------------------------

    valid_references = unique_references(
        valid_references
    )

    invalid_references = unique_references(
        invalid_references
    )

    # --------------------------------------------------------
    # 9.4 Determinar estado general
    # --------------------------------------------------------

    required = bool(re.search(r"\b(?:articulo|art\.?|citando|cita|articulos)\b", normalize_text(question)))
    missing = required and not valid_references
    if missing:
        warnings.append({"message": "La consulta requiere al menos una cita directa respaldada."})
    if missing:
        status = "referencias_requeridas_ausentes"
    elif invalid_references:

        status = "referencias_no_validadas"

    elif warnings:

        status = "validacion_parcial"

    elif valid_references:

        status = "todas_las_referencias_validadas"

    else:

        status = "sin_referencias_detectadas"

    # --------------------------------------------------------
    # 9.5 Resumen
    # --------------------------------------------------------

    summary = {

        "total_referencias": (

            len(valid_references)

            + len(invalid_references) + len(cross_references)

        ),

        "referencias_validas": len(valid_references),
        "remisiones_documentadas": len(cross_references),

        "referencias_no_validadas": len(
            invalid_references
        ),

        "advertencias": len(
            warnings
        ),

    }

    return {

        "valid": (

            len(invalid_references) == 0

            and len(warnings) == 0

        ),

        "status": status,

        "references": valid_references,
        "cross_references": cross_references,

        "invalid_references": invalid_references,

        "warnings": warnings,

        "summary": summary,

    }


# ============================================================
# 10. REPORTE DE VALIDACIÓN
# ============================================================

def print_validation_report(
    result: dict
) -> None:
    """
    Imprime un reporte legible de la validación.
    """

    print("\n" + "=" * 65)

    print("REPORTE DE VALIDACIÓN DE CITAS")

    print("=" * 65)

    print(
        "\nEstado:",
        result.get("status")
    )

    print(
        "\nResumen:",
        result.get("summary", {})
    )

    print("\nREFERENCIAS VALIDADAS:")

    for reference in result.get(
        "references",
        []
    ):

        print(

            f"- {reference['framework']} | "

            f"Artículo {reference['article']}"

        )

    print("\nREMISIONES DOCUMENTADAS:")
    for reference in result.get("cross_references", []):
        print(f"- {reference['framework']} | Artículo {reference['article']}: {reference['message']}")

    print("\nREFERENCIAS NO VALIDADAS:")

    for reference in result.get(
        "invalid_references",
        []
    ):

        print(

            f"- {reference['framework']} | "

            f"Artículo {reference['article']}"

        )

    print("\nADVERTENCIAS:")

    for warning in result.get(
        "warnings",
        []
    ):

        print(
            "-",
            warning["message"]
        )

    print("\n" + "=" * 65)


# V7: añade control conceptual independiente de la comprobación documental.
_validate_documentary = validate_citations
def validate_citations(answer, sources, question="", context=""):
    from legal_knowledge import concept_warnings
    result = _validate_documentary(answer, sources, question, context)
    alerts = concept_warnings(answer)
    result["concept_warnings"] = alerts
    if alerts:
        result["valid"] = False
        result["status"] = "requiere_revision_conceptual"
    return result


def validate_technical(answer, evidence):
    from legal_knowledge import technical_references
    refs = technical_references(answer)
    supported = technical_references(evidence)
    # Section headings require explicit documentary heading, not just a number.
    for ref in refs:
        if ref.startswith("SECCION "):
            number = ref.split()[1]
            if re.search(r"(?m)^\s*" + re.escape(number) + r"\s+[A-Za-z]", evidence): supported.add(ref)
    return {"valid": not bool(refs-supported), "verified": sorted(refs & supported), "unsupported": sorted(refs-supported), "status": "sin_referencias_detectadas" if not refs else "referencias_no_validadas" if refs-supported else "identificadores_localizados_no_validacion_semantica"}
