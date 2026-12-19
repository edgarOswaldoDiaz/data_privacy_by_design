
from pathlib import Path


# ============================================================
# 1. ESTÁNDARES ISO
# ============================================================

ISO_STANDARDS = {
    "iso-23894": "ISO/IEC 23894:2023",
    "iso-27001": "ISO/IEC 27001:2022",
    "iso-27018": "ISO/IEC 27018:2025",
    "iso-27701": "ISO/IEC 27701:2025",
    "iso-31700": "ISO/IEC 31700-1:2023",
    "iso-38505": "ISO/IEC 38505-1:2026",
    "iso-42001": "ISO/IEC 42001:2023",
}


# ============================================================
# 2. CASOS DE USO NIST AI 600-1
# ============================================================

NIST_AI_600_1_CASES = {
    "01_caso_uso_cbrn",
    "09_caso_uso_seguridad_informacion",
    "caso_uso_11_contenido_obsceno_degradante_abusivo",
    "caso_uso_12_integracion_cadena_valor_componentes",
}


# ============================================================
# 3. OWASP TOP 10 FOR LLM APPLICATIONS 2026
# ============================================================

OWASP_LLM_2026 = {
    "llm01": "Prompt Injection",
    "llm02": "Sensitive Information Disclosure",
    "llm03": "Excessive Agency",
    "llm04": "Supply Chain",
    "llm05": "Data and Model Poisoning",
    "llm06": "Unbounded Consumption",
    "llm07": "Misinformation",
    "llm08": "Hidden Context Exposure",
    "llm09": "Vector and Embedding Weaknesses",
    "llm10": "Improper Output Handling",
}

OWASP_COMMIT = "9253e38ade58e959b531c0c5c9a4842272c9cd0e"

OWASP_SOURCE_URL = (
    "https://github.com/GenAI-Security-Project/"
    "GenAI-LLM-Top10/tree/"
    f"{OWASP_COMMIT}/2026/final"
)


# ============================================================
# 4. FUNCIÓN PRINCIPAL DE CLASIFICACIÓN
# ============================================================

def classify(path: Path):

    stem = path.stem.lower()
    suffix = path.suffix.lower()
    ruta_partes = [parte.lower() for parte in path.parts]

    # --------------------------------------------------------
    # 4.1 OWASP Top 10 for LLM Applications 2026
    # --------------------------------------------------------

    if "owasp" in ruta_partes and stem.startswith("llm"):

        codigo = stem[:5].lower()
        categoria = OWASP_LLM_2026.get(codigo)

        if categoria:

            return {
                "tipo_documento": "estandar_seguridad",
                "normativa": "OWASP Top 10 for LLM Applications 2026",
                "jurisdiccion": "Internacional",
                "categoria_riesgo": codigo.upper(),
                "nombre_riesgo": categoria,
                "organismo_emisor": "OWASP GenAI Security Project",
                "version": "2026",
                "commit": OWASP_COMMIT,
                "licencia": "CC BY-SA 4.0",
                "url_fuente": OWASP_SOURCE_URL
            }

    # --------------------------------------------------------
    # 4.2 Identificación de estándares ISO
    # --------------------------------------------------------

    for prefix, standard in ISO_STANDARDS.items():

        if stem == prefix or stem.startswith(prefix + "_"):

            return {
                "tipo_documento": "estandar_tecnico",
                "normativa": standard,
                "jurisdiccion": "Internacional"
            }

    # --------------------------------------------------------
    # 4.3 Clasificación de diagramas
    # --------------------------------------------------------

    if suffix in {".png", ".jpg", ".jpeg", ".svg"}:

        if "lfpdppp" in stem:
            normativa = "LFPDPPP"
            jurisdiccion = "México"

        elif "lgpdppso" in stem:
            normativa = "LGPDPPSO"
            jurisdiccion = "México"

        elif "oecd_ai" in stem:
            normativa = "OECD AI Principles"
            jurisdiccion = "Internacional"

        elif "oecd_privacy" in stem:
            normativa = "OECD Privacy Guidelines"
            jurisdiccion = "Internacional"

        else:
            normativa = "No clasificada"
            jurisdiccion = "No determinada"

        return {
            "tipo_documento": "diagrama",
            "normativa": normativa,
            "jurisdiccion": jurisdiccion
        }

    # --------------------------------------------------------
    # 4.4 Casos de uso anteriores de NIST AI 600-1
    # --------------------------------------------------------

    if stem in NIST_AI_600_1_CASES:

        return {
            "tipo_documento": "caso_uso",
            "normativa": "NIST AI 600-1",
            "jurisdiccion": "Internacional"
        }

    # --------------------------------------------------------
    # 4.5 Documentos NIST
    # --------------------------------------------------------

    if "nist" in stem:

        if "ai_600_1" in stem:
            normativa = "NIST AI 600-1"

        elif "ai_rmf" in stem:
            normativa = "NIST AI RMF 1.0"

        elif "privacy_framework" in stem:
            normativa = "NIST Privacy Framework"

        else:
            normativa = "NIST"

        if "ishikawa" in stem:
            tipo = "diagrama"

        elif "caso_practico" in stem or "caso_uso" in stem:
            tipo = "caso_uso"

        elif "indice" in stem:
            tipo = "indice"

        elif "escrito" in stem:
            tipo = "marco_tecnico"

        else:
            tipo = "documentacion_general"

        return {
            "tipo_documento": tipo,
            "normativa": normativa,
            "jurisdiccion": "Internacional"
        }

    # --------------------------------------------------------
    # 4.6 Reglamento Europeo de Inteligencia Artificial
    # --------------------------------------------------------

    if stem.startswith("ai_act_ue_") or stem == "ai_act_ue":

        return {
            "tipo_documento": "marco_normativo",
            "normativa": "EU AI Act",
            "jurisdiccion": "Unión Europea",
            "organismo_emisor": "Unión Europea",
            "version": "2024"
        }

    # --------------------------------------------------------
    # 4.7 Clasificación documental general
    # --------------------------------------------------------

    if "casodeuso" in stem or "caso_uso" in stem:
        tipo = "caso_uso"

    elif "owasp" in stem:
        tipo = "estandar_seguridad"

    elif "principios" in stem or "oecd" in stem:
        tipo = "principios"

    elif any(x in stem for x in (
        "rgpd",
        "rgpg",
        "lfpdppp",
        "lgpdppso",
        "regulacion",
        "ai_act_ue"
    )):
        tipo = "marco_normativo"

    else:
        tipo = "documentacion_general"

    # --------------------------------------------------------
    # 4.8 Identificación de normativa y jurisdicción
    # --------------------------------------------------------

    if "lfpdppp" in stem:
        normativa = "LFPDPPP"
        jurisdiccion = "México"

    elif "lgpdppso" in stem:
        normativa = "LGPDPPSO"
        jurisdiccion = "México"

    elif "rgpd" in stem or "rgpg" in stem:
        normativa = "RGPD"
        jurisdiccion = "Unión Europea"

    elif (
        "ai_act_ue" in stem
        or "eu_ai_act" in stem
        or "regulacion_eu" in stem
    ):
        normativa = "EU AI Act"
        jurisdiccion = "Unión Europea"

    elif "owasp" in stem:
        normativa = "OWASP"
        jurisdiccion = "Internacional"

    elif "oecd" in stem:
        normativa = "OECD"
        jurisdiccion = "Internacional"

    else:
        normativa = "No clasificada"
        jurisdiccion = "No determinada"

    return {
        "tipo_documento": tipo,
        "normativa": normativa,
        "jurisdiccion": jurisdiccion
    }
