
import re
from typing import Optional

# ============================================================
# CONFIGURACIÓN
# ============================================================

MAX_ARTICLE_CHARS = 1800
ARTICLE_OVERLAP = 180

# ============================================================
# DETECCIÓN DE ARTÍCULOS
# ============================================================

# México:
# Los artículos pueden estar dentro de una misma línea.
# Ejemplo: Artículo 1. La presente Ley...
#
# Se distingue la A mayúscula para evitar referencias como
# "artículo 5" dentro del contenido.

MEXICO_ARTICLE_PATTERN = re.compile(
    r"(?<!\w)Artículo[ \t]+(\d+[A-Za-z]?)\."
)

# Europa:
# El encabezado debe ocupar una línea completa.
# Se distingue entre "Artículo" y "artículo".

EUROPE_ARTICLE_PATTERN = re.compile(
    r"^[ \t]*Artículo[ \t]+(\d+[A-Za-z]?)[ \t]*$",
    re.MULTILINE
)

# Patrón general para compatibilidad.
ARTICLE_PATTERN = EUROPE_ARTICLE_PATTERN

# ============================================================
# DETECCIÓN DE CAPÍTULOS
# ============================================================

CHAPTER_PATTERN = re.compile(
    r"(?<!\w)Capítulo[ \t]+([IVXLCDM]+)\b"
    r"(?:[ \t]+([^\n]+))?",
    re.IGNORECASE
)

# ============================================================
# ESTRUCTURA INTERNA DE LOS ARTÍCULOS
# ============================================================

NUMBERED_PATTERN = re.compile(
    r"^[ \t]*(\d{1,2})[.)][ \t]+",
    re.MULTILINE
)

LETTERED_PATTERN = re.compile(
    r"^[ \t]*([a-zñ])[.)][ \t]+",
    re.IGNORECASE | re.MULTILINE
)


# ============================================================
# NORMALIZACIÓN
# ============================================================

def normalize_text(text: str) -> str:
    """Normaliza saltos de línea sin eliminar la estructura."""

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\x00", "")

    return text.strip()


# ============================================================
# DETECCIÓN AUTOMÁTICA DEL FORMATO
# ============================================================

def detect_document_format(text: str) -> str:
    """
    Identifica el formato del documento.

    Devuelve:
        mexico: artículos integrados en texto continuo.
        europe: encabezados independientes.
        unknown: formato no identificado.
    """

    european_matches = list(
        EUROPE_ARTICLE_PATTERN.finditer(text)
    )

    mexican_matches = list(
        MEXICO_ARTICLE_PATTERN.finditer(text)
    )

    # Los documentos europeos tienen encabezados independientes.
    if len(european_matches) >= 2:
        return "europe"

    # Los documentos mexicanos tienen encabezados en texto continuo.
    if len(mexican_matches) >= 2:
        return "mexico"

    return "unknown"


def get_article_pattern(document_format: str):
    """Obtiene la expresión regular según el formato documental."""

    if document_format == "mexico":
        return MEXICO_ARTICLE_PATTERN

    if document_format == "europe":
        return EUROPE_ARTICLE_PATTERN

    return None


# ============================================================
# METADATOS DE CAPÍTULO
# ============================================================

def detect_chapter(
    text: str,
    position: int,
    document_format: str = "europe"
) -> Optional[str]:
    """Obtiene el capítulo vigente antes del artículo."""

    current = None

    for match in CHAPTER_PATTERN.finditer(text, 0, position):

        number = match.group(1).upper()
        title = (match.group(2) or "").strip()

        current = f"Capítulo {number}"

        if title:
            current += f" — {title[:200]}"

    return current


# ============================================================
# EXTRACCIÓN DEL ENCABEZADO Y CUERPO
# ============================================================

def extract_article_content(
    article_text: str,
    document_format: str
):
    """
    Separa encabezado, título y cuerpo.

    México:
        Artículo 1. Texto del artículo...

    Europa:
        Artículo 1
        Objeto
        Texto del artículo...
    """

    article_text = article_text.strip()

    lines = article_text.splitlines()

    if document_format == "mexico":

        match = MEXICO_ARTICLE_PATTERN.match(article_text)

        if not match:
            return "", "", article_text

        header = match.group(0).strip()

        body = article_text[match.end():].strip()

        title = header

        return header, title, body

    # Formato europeo.
    if document_format == "europe":

        if not lines:
            return "", "", article_text

        header = lines[0].strip()

        title = lines[1].strip() if len(lines) > 1 else ""

        body = "\n".join(lines[2:]).strip()

        return header, title, body

    # Formato desconocido.
    header = lines[0].strip() if lines else ""

    title = lines[1].strip() if len(lines) > 1 else ""

    body = "\n".join(lines[2:]).strip()

    return header, title, body


# ============================================================
# EXTRACCIÓN DEL TÍTULO
# ============================================================

def extract_article_title(
    article_text: str,
    document_format: str = "europe"
) -> str:

    _, title, _ = extract_article_content(
        article_text,
        document_format
    )

    return title[:300]


# ============================================================
# FRAGMENTACIÓN POR LONGITUD
# ============================================================

def split_by_length(
    text: str,
    max_chars: int = MAX_ARTICLE_CHARS,
    overlap: int = ARTICLE_OVERLAP
) -> list[str]:
    """Divide texto extenso respetando límites de palabras y párrafos."""

    text = text.strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    chunks = []

    start = 0
    text_length = len(text)

    while start < text_length:

        end = min(start + max_chars, text_length)

        if end < text_length:

            candidates = [
                text.rfind("\n\n", start, end),
                text.rfind("\n", start, end),
                text.rfind(". ", start, end),
                text.rfind(" ", start, end)
            ]

            boundary = max(candidates)

            if boundary > start + int(max_chars * 0.60):
                end = boundary + 1

        part = text[start:end].strip()

        if part:
            chunks.append(part)

        if end >= text_length:
            break

        next_start = max(end - overlap, start + 1)

        start = next_start

    return chunks


# ============================================================
# DETECCIÓN DE UNIDADES ESTRUCTURALES
# ============================================================

def find_structural_units(text: str) -> list[str]:
    """
    Identifica numerales, incisos o párrafos.

    Conserva el texto introductorio y evita perder el primer numeral.
    """

    text = text.strip()

    if not text:
        return []

    for pattern in (NUMBERED_PATTERN, LETTERED_PATTERN):

        matches = list(pattern.finditer(text))

        if len(matches) >= 2:

            units = []

            first_start = matches[0].start()

            # Texto introductorio anterior al primer numeral.
            introduction = text[:first_start].strip()

            if introduction:
                units.append(introduction)

            # Cada numeral/inciso inicia una unidad.
            for index, match in enumerate(matches):

                start = match.start()

                end = (
                    matches[index + 1].start()
                    if index + 1 < len(matches)
                    else len(text)
                )

                unit = text[start:end].strip()

                if unit:
                    units.append(unit)

            return units

    # Si no existen numerales suficientes, utilizar párrafos.
    paragraphs = [
        part.strip()
        for part in re.split(r"\n\s*\n", text)
        if part.strip()
    ]

    if len(paragraphs) >= 2:
        return paragraphs

    return [text]


# ============================================================
# FRAGMENTACIÓN HÍBRIDA
# ============================================================

def split_article_hybrid(
    article_text: str,
    max_chars: int = MAX_ARTICLE_CHARS,
    overlap: int = ARTICLE_OVERLAP,
    document_format: str = "europe"
) -> list[str]:
    """
    Fragmentación híbrida:

    1. Conserva artículos pequeños completos.
    2. Identifica numerales e incisos.
    3. Agrupa unidades cuando sea posible.
    4. Divide unidades extensas por longitud.
    5. Conserva el encabezado y título en cada fragmento.
    """

    article_text = article_text.strip()

    if not article_text:
        return []

    if len(article_text) <= max_chars:
        return [article_text]

    header, title, body = extract_article_content(
        article_text,
        document_format
    )

    prefix_parts = [header]

    if title and title != header:
        prefix_parts.append(title)

    prefix = "\n".join(
        part for part in prefix_parts if part
    ).strip()

    if not body:
        return split_by_length(
            article_text,
            max_chars,
            overlap
        )

    available_chars = max_chars - len(prefix) - 2

    if available_chars <= 100:
        return split_by_length(
            article_text,
            max_chars,
            overlap
        )

    units = find_structural_units(body)

    chunks = []
    current_units = []

    def build_chunk(units_to_use):

        content = "\n\n".join(units_to_use)

        if prefix:
            return f"{prefix}\n{content}".strip()

        return content.strip()

    def flush():

        if current_units:

            chunk = build_chunk(current_units)

            if chunk:
                chunks.append(chunk)

    for unit in units:

        candidate_units = current_units + [unit]

        candidate = build_chunk(candidate_units)

        if len(candidate) <= max_chars:

            current_units.append(unit)
            continue

        # Guardar el grupo anterior.
        if current_units:

            flush()
            current_units.clear()

        single = build_chunk([unit])

        if len(single) <= max_chars:

            current_units.append(unit)

        else:
            # La unidad individual supera el límite.
            subchunks = split_by_length(
                unit,
                max_chars=available_chars,
                overlap=overlap
            )

            for subchunk in subchunks:

                if prefix:
                    chunk = f"{prefix}\n{subchunk}".strip()
                else:
                    chunk = subchunk.strip()

                chunks.append(chunk)

    flush()

    return chunks or split_by_length(
        article_text,
        max_chars,
        overlap
    )


# ============================================================
# COMPATIBILIDAD
# ============================================================

def split_long_article(
    text: str,
    max_chars: int = MAX_ARTICLE_CHARS
) -> list[str]:

    return split_article_hybrid(
        text,
        max_chars=max_chars
    )


# ============================================================
# FRAGMENTACIÓN DEL DOCUMENTO JURÍDICO
# ============================================================

def split_legal_document(text: str) -> list[dict]:
    """
    Fragmenta un documento jurídico por artículos.

    Metadatos generados:
        text
        capitulo
        articulo
        titulo_articulo
        parte_articulo
    """

    text = normalize_text(text)

    document_format = detect_document_format(text)

    article_pattern = get_article_pattern(document_format)

    if article_pattern is None:
        return []

    matches = list(article_pattern.finditer(text))

    if not matches:
        return []

    results = []

    for index, match in enumerate(matches):

        start = match.start()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        article_text = text[start:end].strip()

        if not article_text:
            continue

        article_number = match.group(1)

        chapter = detect_chapter(
            text,
            start,
            document_format
        )

        title = extract_article_title(
            article_text,
            document_format
        )

        parts = split_article_hybrid(
            article_text,
            max_chars=MAX_ARTICLE_CHARS,
            overlap=ARTICLE_OVERLAP,
            document_format=document_format
        )

        # Numeración consecutiva e independiente por artículo.
        for part_number, part_text in enumerate(parts, start=1):

            results.append({
                "text": part_text,
                "capitulo": chapter or "No identificado",
                "articulo": article_number,
                "titulo_articulo": title,
                "parte_articulo": part_number
            })

    return results


# ============================================================
# VALIDACIÓN DE DOCUMENTOS COMPATIBLES
# ============================================================

def legal_document_supported(
    source: str,
    normativa: Optional[str]
) -> bool:

    supported = {
        "LFPDPPP",
        "LGPDPPSO",
        "RGPD",
        "EU AI Act"
    }

    return normativa in supported
