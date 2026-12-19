"""V11.1: catálogo revisable para el caso académico CompraFácil.

Los resúmenes normativos se basan en los artículos del corpus 2025 exportados
por el usuario. Cada fila exige evidencia oficial local con anclas textuales;
no verifica vigencia, integridad del artículo ni equivalencia semántica.
"""
import re
from legal_knowledge import normalize

VERSION = "11.2"
# Las anclas son comprobaciones conservadoras de texto, no predicados jurídicos.
ROWS = [
    ("Inventario y clasificación",
     {2: ("datos personales", "datos personales sensibles"), 5: ("principios", "responsabilidad")},
     "El texto define las categorías de datos y exige observar los principios del tratamiento. No prescribe un formato de inventario.",
     "Inventariar y clasificar los datos por finalidad y área.",
     "Catálogo de datos, etiquetas de sensibilidad y permisos.",
     "Asignar responsables del inventario y revisión.",
     "Inventario fechado, diccionario y acta de revisión."),
    ("Consentimiento",
     {7: ("consentimiento", "financieros o patrimoniales"), 8: ("sensibles", "por escrito"), 9: ("no estara obligado", "consentimiento"), 36: ("transferencias", "sin el consentimiento")},
     "El tratamiento está sujeto a consentimiento salvo excepciones; los datos financieros o patrimoniales requieren consentimiento expreso, con las excepciones citadas. Para datos sensibles, consentimiento expreso y por escrito cuando corresponda.",
     "Clasificar tratamientos, documentar excepciones aplicables y habilitar revocación.",
     "Registro versionado de consentimiento, formulario y mecanismo de revocación.",
     "Revisar finalidad, categoría y excepción antes de recolectar.",
     "Constancias de consentimiento o excepción, versión del aviso y registro de revocación."),
    ("Calidad, finalidad y conservación",
     {10: ("exactos", "suprimidos"), 11: ("finalidad distinta", "consentimiento"), 12: ("necesario", "relevante")},
     "Procurar calidad de datos, limitar el tratamiento a sus finalidades y a los datos necesarios; suprimir cuando corresponda, atendiendo al bloqueo y plazos aplicables. Una finalidad distinta requiere nuevamente consentimiento según el texto.",
     "Depurar duplicados, revisar finalidades y definir plazos por categoría.",
     "Reglas de deduplicación, actualización, bloqueo y eliminación.",
     "Aprobar calendario de conservación con revisión de excepciones.",
     "Reporte de calidad, calendario aprobado y bitácoras de bloqueo y supresión."),
    ("Aviso de privacidad",
     {14: ("aviso de privacidad", "decisiones informadas"), 15: ("aviso de privacidad", "finalidades"), 16: ("modalidad simplificada", "integral")},
     "Informar sobre el tratamiento mediante el aviso con sus elementos mínimos y ponerlo a disposición en la modalidad correspondiente.",
     "Publicar aviso integral y presentar aviso simplificado en la recolección electrónica.",
     "Página accesible, versión del aviso y enlace desde formularios.",
     "Revisión y aprobación de cada cambio en el aviso.",
     "Versiones fechadas, capturas de publicación y pruebas de disponibilidad."),
    ("Seguridad y confidencialidad",
     {18: ("medidas de seguridad", "administrativas", "no autorizado"), 20: ("confidencialidad", "subsistira")},
     "Establecer y mantener medidas administrativas, técnicas y físicas acordes con el riesgo; establecer mecanismos de confidencialidad.",
     "Restringir accesos por función y revisar periódicamente los permisos.",
     "Accesos por roles, cifrado, respaldos y monitoreo, según evaluación de riesgo.",
     "Capacitación, acuerdos de confidencialidad y revisión de accesos.",
     "Matriz de permisos, registros de acceso, pruebas de restauración y constancias de capacitación."),
    ("Vulneraciones de seguridad",
     {19: ("vulneraciones de seguridad", "forma inmediata")},
     "Informar inmediatamente a las personas titulares cuando la vulneración afecte significativamente sus derechos patrimoniales o morales.",
     "Definir flujo de identificación, valoración y comunicación de incidentes.",
     "Alertas, registro de incidentes y trazabilidad de comunicaciones.",
     "Responsables y criterios de valoración de afectación.",
     "Bitácora con evaluación, decisiones, fechas y comunicaciones, si proceden."),
    ("Derechos ARCO",
     {21: ("derechos arco", "no es requisito previo"), 22: ("acceder", "datos personales"), 23: ("rectificacion", "inexactos"), 24: ("cancelacion", "bloqueo"), 25: ("no estara obligado a cancelar",), 26: ("oponerse", "obligacion legal")},
     "Facilitar acceso, rectificación, cancelación y oposición sin condicionar un derecho al ejercicio de otro; considerar las condiciones y excepciones que prevé el texto.",
     "Habilitar atención de solicitudes con identificación, seguimiento y resolución.",
     "Portal o canal de solicitudes con folio, estados y acceso restringido.",
     "Procedimiento de atención, revisión de excepciones y asignación de responsables.",
     "Registro de solicitudes, resoluciones, tiempos de atención y pruebas de seguimiento."),
    ("Transferencias a terceros",
     {35: ("transferir", "aviso de privacidad", "tercero receptor"), 36: ("transferencias", "sin el consentimiento")},
     "En transferencias a terceros distintos de la persona encargada, comunicar aviso y finalidades y considerar aceptación o excepciones aplicables; el tercero receptor asume las obligaciones indicadas.",
     "Clasificar destinatarios y revisar transferencias y sus fundamentos antes de autorizarlas.",
     "Registro de destinatarios y trazabilidad de envíos autorizados.",
     "Revisión de contratos y documentación de excepciones.",
     "Registro de transferencias, contratos revisados y constancias de autorización o excepción."),
]

def norm(text):
    return re.sub(r"\s+", " ", normalize(text)).strip()

def applicable(question, cases, framework):
    """No se usa para otros casos ni para preguntas legales específicas."""
    q = norm(question)
    if framework != "LFPDPPP" or not re.search(r"caso (?:de uso|practico)", q):
        return False
    broad = all(x in q for x in ("escenario", "riesgos", "controles"))
    simple = bool(re.fullmatch(r"[¿ ]*(?:explica|describe|analiza|resume)\s+(?:el\s+)?caso (?:de uso|practico)(?: documentado)? (?:de|del) (?:la )?lfpdppp(?:\s*:\s*lfpdppp–mexico_casodeuso\.md)?[.?! ]*", q))
    if not (broad or simple):
        return False
    if re.search(r"\b(?:solo|solamente|unicamente|exactamente|sin recomendaciones)\b", q):
        return False
    if not cases:
        return False
    names = {norm(f["metadata"].get("source", "")).replace("\\", "/").split("/")[-1] for f in cases}
    if names != {"lfpdppp–mexico_casodeuso.md"}:
        return False
    return "comprafacil" in norm(" ".join(f["content"] for f in cases))

def matrix_articles():
    return list(dict.fromkeys(n for _, conditions, *_ in ROWS for n in conditions))

def build_matrix(official):
    by_article = {}
    for f in official:
        m = f["metadata"]
        if m.get("normativa") == "LFPDPPP" and m.get("origen") == "fuentes_oficiales" and m.get("articulo") is not None:
            by_article.setdefault(str(m["articulo"]), []).append(f)
    rows, missing = [], []
    for topic, conditions, obligation, action, tech, admin, proof in ROWS:
        absent = []
        for number, anchors in conditions.items():
            evidence = by_article.get(str(number), [])
            body = norm(" ".join(f["content"] for f in sorted(evidence, key=lambda f: int(f["metadata"].get("parte_articulo") or 1))))
            if not evidence or not all(norm(a) in body for a in anchors):
                absent.append(str(number))
        if absent:
            missing.append({"tema": topic, "articulos_sin_ancla_comprobada": absent})
            continue
        articles = [str(n) for n in conditions]
        rows.append({"tema": topic, "fundamento": "; ".join(f"LFPDPPP, artículo {n}" for n in articles),
                     "articulos": articles, "obligacion_o_alcance_documental": obligation,
                     "accion_propuesta": action, "control_tecnologico_propuesto": tech,
                     "control_administrativo_propuesto": admin, "evidencia_propuesta": proof,
                     "evidence_ids": [f["id"] for n in articles for f in by_article[n]]})
    return rows, {"status": "cobertura_parcial" if missing else "anclas_textuales_localizadas",
                  "filas": len(rows), "filas_previstas": len(ROWS), "filas_omitidas": missing,
                  "validacion_semantica": False,
                  "message": "Catálogo editorial; se comprobaron metadatos y anclas textuales. Las acciones, controles y registros son propuestas, no certificación ni prueba de ejecución."}

RISK_PATTERNS = [
    (r"duplicad", "Bases de datos duplicadas."),
    (r"(?:conserv|almacen).{0,140}(?:no (?:es|son) necesari|innecesari|ya no)|informacion.{0,50}ya no", "Conservación de información que dejó de ser necesaria."),
    (r"(?:ausencia|falta|no (?:existe|cuenta|hay)).{0,120}(?:arco|solicitudes)|(?:arco|solicitudes).{0,100}(?:ausencia|falta)", "Falta de procedimientos para atender solicitudes de derechos ARCO."),
    (r"emplead.{0,150}(?:acceso|informacion)|acceso.{0,120}(?:emplead|no autorizad)", "Acceso a datos por personal que no los requiere o sin autorización."),
    (r"(?:falta|ausencia|no (?:existe|cuenta|hay)).{0,140}transferencia|transferencia.{0,100}(?:sin document|falta)", "Falta de documentación sobre transferencias a proveedores."),
]

def extract_scenario(cases):
    text = norm(" ".join(f["content"] for f in cases))
    if "comercio electronico" in text:
        scenario = "El caso académico presenta a CompraFácil México como una empresa ficticia de comercio electrónico."
    else:
        scenario = "El caso académico presenta a CompraFácil México."
    if "auditoria interna" in text:
        scenario += " El escenario incluye una auditoría interna."
    risks = [description for pattern, description in RISK_PATTERNS if re.search(pattern, text)]
    result = "**Escenario documentado (síntesis controlada)**\n\n" + scenario + "\n\n**Riesgos identificados mediante anclas del caso**\n\n"
    result += "\n".join("- " + r for r in risks) if risks else "No se localizaron anclas suficientes para resumir los riesgos. Consulte el texto del caso."
    if len(risks) < len(RISK_PATTERNS):
        result += "\n\nLa selección de riesgos es conservadora y no exhaustiva; consulte el documento del caso."
    return result

def matrix_markdown(rows):
    headings = ["Tema", "Fundamento", "Obligación o alcance", "Acción propuesta",
                "Control tecnológico", "Control administrativo", "Evidencia propuesta"]
    keys = ["tema", "fundamento", "obligacion_o_alcance_documental", "accion_propuesta",
            "control_tecnologico_propuesto", "control_administrativo_propuesto", "evidencia_propuesta"]
    lines = ["| " + " | ".join(headings) + " |", "| " + " | ".join(["---"] * len(keys)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row[k].replace("|", "\\|").replace("\n", " ") for k in keys) + " |")
    return "\n".join(lines)
