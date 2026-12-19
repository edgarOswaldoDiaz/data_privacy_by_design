from pathlib import Path
from collections import Counter
import json
import os
import time
import chromadb
import requests
import streamlit as st
from rag import ask, CHAT_MODEL, EMBED_MODEL, OLLAMA_URL, VERSION

st.set_page_config(page_title='Legalidad y Protección de la Información', page_icon='🛡️', layout='wide')
DB = os.getenv('RAG_CHROMA_DIR', r'C:\RAG_LEGALIDAD_DB\chroma_db')
COLLECTION = 'legalidad_proteccion_informacion'

@st.cache_resource
def connect(path):
    if not Path(path).is_dir():
        raise FileNotFoundError('No existe el directorio de ChromaDB configurado.')
    return chromadb.PersistentClient(path=path).get_collection(COLLECTION)

@st.cache_data(ttl=60)
def inventory(path):
    col = connect(path)
    rows = col.get(include=['metadatas'])['metadatas']
    counts = Counter((m.get('normativa','No clasificada'),m.get('origen',''),m.get('tipo_documento',''),m.get('source','')) for m in rows)
    return [dict(normativa=k[0], origen=k[1], tipo=k[2], documento=k[3], fragmentos=v) for k,v in sorted(counts.items())]

st.title('🛡️ Legalidad y Protección de la Información')
st.caption('Asistente documental local · RAG V11.2 · Consulta académica, no certificación jurídica')
if 'history' not in st.session_state: st.session_state.history = []
try:
    col = connect(DB)
    docs = inventory(DB)
    count = col.count()
except Exception as exc:
    st.error(f'No se pudo abrir la colección existente: {exc}')
    st.stop()
frameworks = sorted({d['normativa'] for d in docs if d['normativa'] != 'No clasificada'} | {'OECD AI Principles','OECD Privacy Guidelines','OWASP Top 10 LLM','OWASP Agentic AI'})
with st.sidebar:
    st.header('Sistema local')
    st.metric('Fragmentos indexados', count)
    mode = st.radio('Procesamiento', ['auto','fast','deep'], format_func=lambda x: {'auto':'Automático','fast':'Rápido · Llama 3.2:3b','deep':'Profundo · Qwen3:8b'}[x])
    st.caption(f'Embeddings: {EMBED_MODEL}')
    st.caption('CompraFácil: matriz documental sin modelo en Automático/Rápido; Profundo redacta el escenario y conserva la matriz.')
    reuse = st.checkbox('Reutilizar consultas idénticas de esta sesión', value=False)
    if st.button('Comprobar Ollama'):
        try:
            r = requests.get(OLLAMA_URL+'/api/tags', timeout=5); r.raise_for_status()
            st.success('Ollama responde')
            st.write([m.get('name') for m in r.json().get('models',[])])
        except Exception as exc: st.error(str(exc))
    module = st.radio('Módulos', ['Consulta libre','Consulta normativa','Casos de uso','Comparador','Biblioteca documental','Evaluación del RAG'])
    st.caption('Las consultas son independientes. El historial permanece en esta sesión.')
    if st.button('Borrar historial de sesión'):
        st.session_state.history = []; st.rerun()

question = None
if module == 'Consulta libre':
    with st.form('free'):
        q = st.text_area('Pregunta', placeholder='¿Qué establece el artículo 5 de la LFPDPPP?')
        if st.form_submit_button('Consultar') and q.strip(): question = q.strip()
elif module == 'Consulta normativa':
    f = st.selectbox('Normativa o marco', frameworks)
    with st.form('norm'):
        topic = st.text_input('Artículo, sección, principio o tema')
        if st.form_submit_button('Consultar normativa') and topic.strip(): question = f'Explica {topic} de {f}. Distingue fundamento documental y recomendaciones.'
elif module == 'Casos de uso':
    cases = [d for d in docs if d['tipo']=='caso_uso']
    f = st.selectbox('Marco del caso', sorted({d['normativa'] for d in cases})) if cases else None
    if f:
        choices = [d for d in cases if d['normativa']==f]
        idx = st.selectbox('Caso documentado', range(len(choices)), format_func=lambda i: choices[i]['documento'])
        case = choices[idx]
        st.caption(f"{case['fragmentos']} fragmentos disponibles; selección solicitada al motor mediante nombre del caso.")
        if st.button('Analizar caso'):
            name = case['documento'].replace('\\','/').split('/')[-1]
            question = f'Explica el caso de uso documentado de {f}: {name}. Identifica escenario, riesgos, fundamento, acciones, controles y evidencias propuestas. Distingue fuente oficial y caso académico.'
    else: st.info('No hay casos clasificados en el índice.')
elif module == 'Comparador':
    with st.form('compare'):
        selected = st.multiselect('Normativas (2 o 3)', frameworks, max_selections=3)
        topic = st.text_input('Tema de comparación', 'Principios de protección de datos')
        if st.form_submit_button('Comparar'):
            if len(selected)<2 or not topic.strip(): st.warning('Selecciona al menos dos normativas y un tema.')
            else: question = f"Compara {topic} entre {', '.join(selected)}. Distingue similitudes, diferencias y límites de la evidencia; no presupongas equivalencias."
elif module == 'Biblioteca documental':
    origin = st.selectbox('Origen', ['Todos']+sorted({d['origen'] for d in docs}))
    f = st.selectbox('Marco', ['Todos']+frameworks)
    filtered = [d for d in docs if (origin=='Todos' or d['origen']==origin) and (f=='Todos' or d['normativa']==f)]
    st.metric('Documentos encontrados',len(filtered)); st.dataframe(filtered,use_container_width=True,hide_index=True)
    st.download_button('Exportar inventario JSON',json.dumps(filtered,ensure_ascii=False,indent=2),'inventario.json','application/json')
    st.info('El inventario refleja metadatos indexados, no una certificación de autenticidad o vigencia.')

if question:
    try:
        start = time.perf_counter()
        cached = next((h for h in reversed(st.session_state.history) if h.get('rag_version') == VERSION and h.get('question') == question and h.get('requested_mode') == mode and h.get('collection_count') == count and h.get('verification_status') == 'referencias_comprobadas_no_certificacion_juridica'), None) if reuse else None
        if cached:
            entry = dict(cached, cached=True, elapsed=round(time.perf_counter()-start,3))
        else:
            preview = st.empty()
            chunks = []
            last_update = [0.0]
            def progress(token):
                chunks.append(token)
                now = time.perf_counter()
                if now-last_update[0] >= 0.3:
                    preview.caption(f'Generando borrador pendiente de validación · {len("".join(chunks))} caracteres recibidos · {now-start:.1f} s')
                    last_update[0] = now
            try:
                with st.spinner('Recuperando evidencia y generando respuesta…'):
                    result = ask(question,col,mode=mode,on_token=progress)
            finally:
                preview.empty()
            entry={k:result.get(k) for k in ('answer','practical_answer','official_evidence','sources','metrics','citation_validation','technical_validation','legal_consistency','verification_status','response_mode','omitted_fragments','generation_model','generation_profile','rag_version','case_matrix','matrix_validation','matrix_markdown','case_evidence','citation_scope','prompt_omitted_case_fragments','documentary_references')}
            entry.update(question=question, module=module, elapsed=round(time.perf_counter()-start,3), requested_mode=mode, collection_count=count, cached=False)
        st.session_state.history.append(entry)
    except Exception as exc: st.error(f'Error durante la consulta: {exc}')

if module == 'Evaluación del RAG':
    st.subheader('Evaluación de consultas de esta sesión')
    rows=[]
    for h in st.session_state.history:
        m=h.get('metrics') or {}; t=h.get('technical_validation') or {}
        rows.append(dict(pregunta=h['question'],recuperacion_s=m.get('retrieval_seconds'),generacion_s=m.get('generation_seconds'),total_s=m.get('total_seconds'),estado=h.get('verification_status'),referencias_tecnicas=len(t.get('verified',[])),omitidos=h.get('omitted_fragments')))
    if rows: st.dataframe(rows,use_container_width=True,hide_index=True)
    else: st.info('Realiza una consulta para obtener métricas reales.')

if module != 'Biblioteca documental' and st.session_state.history:
    history=st.session_state.history
    idx=st.selectbox('Historial de consultas',range(len(history)),index=len(history)-1,format_func=lambda i:f'{i+1}. {history[i]["question"][:110]}')
    h=history[idx]; st.subheader('Resultado'); st.write(h['question'])
    status=h.get('verification_status') or 'sin_estado_de_verificacion'
    if status=='referencias_comprobadas_no_certificacion_juridica':
        if h.get('matrix_validation'):
            st.info('Referencias de la matriz y anclas localizadas; interpretación y propuestas no certificadas.')
        else:
            st.info('Referencias localizadas documentalmente; interpretación no certificada.')
    else: st.warning(f'Estado: {status}')
    if h.get('omitted_fragments'): st.warning(f"Fragmentos omitidos: {h['omitted_fragments']}. Evidencia no exhaustiva.")
    tabs=st.tabs(['Respuesta','Fundamento','Fuentes','Validación','Métricas'])
    with tabs[0]: st.markdown((h.get('practical_answer') if status != 'requiere_revision' else None) or h.get('answer') or 'Sin respuesta')
    with tabs[1]:
        if h.get('official_evidence'): st.markdown(str(h['official_evidence']))
        else: st.caption('No hay fundamento separado; consulta la respuesta completa.')
        if h.get('case_evidence'):
            with st.expander('Texto del caso académico recuperado'):
                st.markdown(h['case_evidence'])
        with st.expander('Respuesta íntegra'): st.markdown(h.get('answer') or '')
    with tabs[2]:
        if h.get('sources'): st.dataframe(h['sources'],use_container_width=True,hide_index=True)
        else: st.info('No se reportaron fuentes.')
    with tabs[3]:
        for key,label in [('citation_validation','Jurídica'),('technical_validation','Técnica'),('legal_consistency','Consistencia'),('matrix_validation','Cobertura de la matriz (anclas textuales)'),('documentary_references','Menciones literales en fuentes oficiales (destino no verificado)')]:
            st.write(label)
            if h.get(key) is not None:
                st.json(h[key])
            else:
                st.caption('No disponible')
        st.caption('La presencia de identificadores no valida semánticamente las afirmaciones.')
    with tabs[4]:
        m=h.get('metrics') or {}; cols=st.columns(3)
        for c,k,label in zip(cols,['retrieval_seconds','generation_seconds','total_seconds'],['Recuperación','Generación','Total']):
            v=m.get(k); c.metric(label, f'{v:.3f} s' if isinstance(v,(int,float)) else 'N/D')
        st.caption(f"Modo: {h.get('response_mode') or 'N/D'} · Modelo: {h.get('generation_model') or 'Sin generación / N/D'}")
        if h.get('response_mode') == 'documental_matriz':
            st.info('Síntesis y matriz controladas sin inferencia de Ollama. Los tiempos corresponden a recuperación y procesamiento local.')
        if m.get('response_processing_seconds') is not None:
            st.caption(f"Preparación de respuesta (incluye generación si existe): {m['response_processing_seconds']:.3f} s")
        perf = {k:m[k] for k in ('prompt_eval_count','eval_count','tokens_per_second','load_duration_seconds','prompt_eval_duration_seconds','eval_duration_seconds') if k in m}
        if perf:
            st.json(perf)
        if h.get('generation_profile'):
            with st.expander('Perfil de ejecución'):
                st.json(h['generation_profile'])
        if h.get("cached"): st.info(f"Consulta reutilizada en {h['elapsed']:.3f} s. Las métricas anteriores corresponden a la ejecución original.")
    if h.get('case_matrix'):
        import csv
        import io
        buf = io.StringIO()
        keys = list(h['case_matrix'][0])
        writer = csv.DictWriter(buf, fieldnames=keys)
        writer.writeheader()
        writer.writerows(h['case_matrix'])
        st.download_button('Exportar matriz CSV', '\ufeff' + buf.getvalue(), 'matriz_caso.csv', 'text/csv')
    st.download_button('Exportar consulta JSON',json.dumps(h,ensure_ascii=False,indent=2,default=str),'consulta_rag.json','application/json')
    st.download_button('Exportar respuesta Markdown',h.get('answer') or '', 'respuesta_rag.md','text/markdown')
