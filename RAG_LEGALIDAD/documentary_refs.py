"""Auditoría de menciones literales en anexos. No resuelve el destino ni interpreta el texto."""
import re

_MENTION = re.compile(
    r"\b(?:art[ií]culos?|arts?\.)\s+(\d+[a-z]?(?:[º°])?"
    r"(?:(?:\s*,\s*|\s+(?:y|e|a|al)\s+)\d+[a-z]?(?:[º°])?)*)",
    re.IGNORECASE,
)

def official_article_headings(fragments):
    """Citas emitidas por el motor, construidas sólo a partir de metadatos oficiales."""
    keys = dict.fromkeys(
        (f.get("metadata", {}).get("normativa"), str(f["metadata"]["articulo"]))
        for f in fragments
        if f.get("metadata", {}).get("origen") == "fuentes_oficiales"
        and f["metadata"].get("normativa") and f["metadata"].get("articulo") is not None
    )
    return "\n".join(f"{framework}, artículo {article}." for framework, article in keys)

def audit_documentary_mentions(fragments):
    """Conserva el destino literal y su contexto; no presupone la normativa destino.

    No incluye encabezados repetidos del propio artículo ni expande rangos.
    Las menciones son trazabilidad de textos reproducidos, NO citas generadas.
    """
    rows = []
    seen = set()
    for f in fragments:
        m = f.get("metadata", {})
        if m.get("origen") != "fuentes_oficiales" or m.get("articulo") is None:
            continue
        content = f.get("content") or ""
        for match in _MENTION.finditer(content):
            target = match.group(1)
            if (target.lower() == str(m["articulo"]).lower()
                    and not content[:match.start()].strip()):
                continue
            # Conservar el fragmento de contexto original para revisar remisiones externas.
            context = content[max(0,match.start()-125):min(len(content),match.end()+125)]
            key = (f.get("id"), target, match.start())
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "normativa_origen": m.get("normativa"),
                "articulo_origen": str(m["articulo"]),
                "fuente_origen": m.get("source"),
                "parte_origen": m.get("parte_articulo"),
                "id_fragmento": f.get("id"),
                "mencion_literal": match.group(0),
                "contexto_literal": context,
                "estado": "mencion_en_texto_oficial_destino_no_verificado",
            })
    return {"status": "menciones_documentales_separadas", "total_menciones": len(rows),
            "menciones": rows,
            "nota": "Menciones reproducidas de fuentes oficiales; pueden ser internas, externas o autorreferencias. No se verifica el contenido de la disposición citada ni se cuentan como citas interpretativas."}
