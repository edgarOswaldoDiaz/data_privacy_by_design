"""Catálogo temático y comprobaciones conservadoras; no certificación legal."""
import re
import unicodedata

def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', str(text).lower()) if not unicodedata.combining(c))

# Artículos de anclaje, no listas exhaustivas. Transferencias: recuperar y leer el texto.
CASE_ANCHORS = {
    'LFPDPPP': [2, 5, 7, 8, 9, 10, 11, 12, 14, 15, 18, 19, 21, 22, 23, 24, 25, 26, 35, 36],
}

def case_anchors(framework, text):
    if framework == 'LFPDPPP' and re.search(r'comprafacil|comercio electronico', normalize(text)):
        return CASE_ANCHORS[framework]
    return []

def concept_warnings(answer):
    text = normalize(answer)
    warnings = []
    if re.search(r'acceso\s*,\s*rectificacion\s*,\s*cancelacion\s*(?:,|y|e)\s*portabilidad', text):
        warnings.append('ARCO significa acceso, rectificación, cancelación y oposición; no portabilidad.')
    if re.search(r'arco[^.\n]{0,160}sin (?:necesidad de cumplir )?requisitos previos', text):
        warnings.append('No confundir independencia entre derechos ARCO con ausencia de requisitos procedimentales.')
    return warnings

# Anclajes de recuperación, no afirmaciones de aplicabilidad.
def technical_source(framework, question, source):
    name = re.sub(r'[^a-z0-9]', '', normalize(source))
    q = normalize(question)
    if framework == 'NIST AI 600-1':
        return '6001' in name or 'genaiprofile' in name
    if framework == 'NIST AI RMF 1.0':
        return ('airmf' in name or 'ai1001' in name) and '6001' not in name and 'genai' not in name
    if framework == 'NIST Privacy Framework':
        return 'privacyframework' in name
    if framework == 'OWASP':
        return ('agentic' in name or 'aiagen' in name) if re.search(r'agentic|agentes', q) else bool(re.search(r'llm(?:0[1-9]|10|applications|top10)', name))
    return False


TECH_ID = re.compile(r"\b(?:GV|MP|MS|MG)-\d+\.\d+-\d{3}\b|\bLLM(?:0[1-9]|10)\b", re.I)

def technical_references(text):
    ids = {m.group().upper() for m in TECH_ID.finditer(text)}
    ids.update("SECCION " + m.group(1) for m in re.finditer(r"\b(?:apartado|secci[oó]n|cl[aá]usula)\s+(\d+(?:\.\d+)+)", text, re.I))
    return ids

def technical_rank(row, question):
    m = row['metadata']; t = normalize(row['content']); q = normalize(question)
    page = int(m.get('pagina') or 0)
    if m.get('normativa','').startswith('NIST') and page and page <= 3:
        return -1000
    if re.search(r'(?m)^\s*(references|bibliography|acknowledgments|table of contents)\s*$', t):
        return -1000
    score = 0
    if re.search(r'seguridad|security|inyeccion|injection', q):
        score += 4 * len(set(re.findall(r'information security|prompt injection|unauthorized access|data breach|vulnerabilit\w*|security measures', t)))
        if re.search(r'(?m)^\s*2\.9\s+information security', t): score += 30
    score += min(6, len(TECH_ID.findall(t)))
    return score
