"""Evaluación reproducible, sin cambios en rag.py ni en la colección.

Recuperación: no genera respuestas (puede usar embeddings de Ollama).
Completa: evalúa respuestas reales y escribe evidencia para revisión humana.
No verifica vigencia legal, fidelidad semántica ni relevancia exhaustiva.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_DEFAULT = r"C:\RAG_LEGALIDAD_DB\chroma_db"
COLLECTION = "legalidad_proteccion_informacion"
PILOT = ("P01","P08","P10","P16","P21","P26","P33","P41","P42","P46","P49","P50")

def normalized(v):
    return "".join(c for c in unicodedata.normalize("NFD", str(v or "").lower()) if not unicodedata.combining(c)).replace("\\","/")

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def metadata_source(m, id_=None):
    return {"id": id_, "framework":m.get("normativa"),"article":m.get("articulo"),
            "origin":m.get("origen"),"type":m.get("tipo_documento"),"source":m.get("source"),
            "article_part":m.get("parte_articulo"),"chunk":m.get("chunk"),"page":m.get("pagina")}

def sources_from_fragments(fragments):
    return [metadata_source(f.get("metadata") or {}, f.get("id")) for f in fragments]

def match(source, target):
    for key, value in target.items():
        if key == "path_regex":
            if not re.search(value,normalized(source.get("source"))): return False
        elif normalized(source.get(key)) != normalized(value): return False
    return True

def dedup(sources):
    result = {}
    for s in sources:
        key = s.get("id") or json.dumps(s,sort_keys=True,ensure_ascii=False,default=str)
        result[key] = s
    return list(result.values())

def coverage(sources, targets):
    return [any(match(s,t) for s in sources) for t in targets]

def fraction(flags):
    return sum(flags)/len(flags) if flags else None

def lexical(answer, patterns):
    text = normalized(answer)
    return [{"patron":p,"hallado":bool(re.search(p,text))} for p in patterns]

def score(case, raw, used, index_sources, result=None):
    raw, used = dedup(raw), dedup(used)
    targets = case["objetivos"]
    indexed = coverage(index_sources,targets)
    retrieved = coverage(raw,targets)
    selected = coverage(used,targets) if result is not None else None
    row = {"id":case["id"],"categoria":case["categoria"],"tipo":case["tipo"],
           "pregunta":case["pregunta"],"objetivos":len(targets),"objetivos_indexados":sum(indexed),
           "objetivos_recuperados":sum(retrieved),"fragmentos_recuperados":len(raw),
           "objetivos_en_fuentes_respuesta":sum(selected) if selected is not None else None,
           "fragmentos_fuentes_respuesta":len(used) if result is not None else None,
           "cobertura_recuperacion":None,"cobertura_fuentes_respuesta":None,
           "fraccion_fragmentos_objetivo":None,"conceptos_en_respuesta":None,
           "control_negativo":None,"estado_recuperacion":None}
    if case["negativa"]:
        if any(indexed): row["control_negativo"]="no_evaluable_objetivo_existe_en_indice"
        elif raw or used: row["control_negativo"]="revisar_recuperacion_no_vacia"
        elif result is None: row["control_negativo"]="sin_evidencia_recuperada"
        else:
            # Este indicador verifica conducta observable, no la verdad de una norma.
            absent = bool(re.search(r"no se encontraron evidencias|no se encontro|no se dispone de evidencia|no hay evidencia|evidencia insuficiente|no hay informacion", normalized(result.get("answer",""))))
            row["control_negativo"]="abstencion_textual_detectada" if absent else "revisar_abstencion"
        row["estado_recuperacion"]="control_negativo"
    else:
        row["cobertura_recuperacion"]=fraction(retrieved)
        row["cobertura_fuentes_respuesta"]=fraction(selected) if selected is not None else None
        row["fraccion_fragmentos_objetivo"]=fraction([any(match(s,t) for t in targets) for s in raw])
        row["estado_recuperacion"]="objetivos_no_indexados" if not all(indexed) else "objetivos_recuperados" if all(retrieved) else "cobertura_parcial" if any(retrieved) else "sin_objetivos_recuperados"
    concepts=[]
    if result is not None:
        # Evitar contar palabras presentes sólo en anexos de los casos controlados.
        valid = result.get("citation_validation") or {}
        counts = valid.get("summary") or {}
        tech = result.get("technical_validation") or {}
        matrix = result.get("matrix_validation") or {}
        profile = result.get("generation_profile") or {}
        answer = result.get("practical_answer") or result.get("answer") or ""
        concepts=lexical(answer,case["conceptos"])
        row.update(conceptos_en_respuesta=fraction([p["hallado"] for p in concepts]),
                   respuesta_no_vacia=bool(answer.strip()),modo_respuesta=result.get("response_mode"),
                   modelo_ejecutado=result.get("generation_model"),llm_usado=profile.get("llm_used"),
                   citas_directas=counts.get("referencias_validas"),remisiones_documentadas=counts.get("remisiones_documentadas"),
                   citas_no_validadas=counts.get("referencias_no_validadas"),citas_detectadas=counts.get("total_referencias"),
                   advertencias=counts.get("advertencias"),estado_validacion_citas=valid.get("status"),
                   alcance_validacion_citas=valid.get("scope","respuesta_generativa_completa"),
                   menciones_documentales=(result.get("documentary_references") or {}).get("total_menciones",0),
                   identificadores_tecnicos_localizados=len(tech.get("verified",[])) if tech else None,
                   identificadores_tecnicos_no_localizados=len(tech.get("unsupported",[])) if tech else None,
                   estado_verificacion=result.get("verification_status"),
                   estado_matriz=matrix.get("status"),filas_matriz=matrix.get("filas"),filas_previstas=matrix.get("filas_previstas"),
                   matriz_completa=(matrix.get("filas")==8 and not matrix.get("filas_omitidas")) if case.get("matriz_completa") else None,
                   fragmentos_omitidos=result.get("omitted_fragments"),fin_generacion=profile.get("done_reason"))
        row["proporcion_citas_directas_localizadas"]=fraction([True]*counts.get("referencias_validas",0)+[False]*counts.get("referencias_no_validadas",0)) if counts else None
    detail={"objetivos":[{"selector":t,"en_indice":indexed[i],"recuperado":retrieved[i],"en_fuentes_respuesta":selected[i] if selected is not None else None} for i,t in enumerate(targets)],
            "senales_lexicas":concepts}
    return row,detail

def write_json(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding="utf-8")

def write_csv(path,rows,fields=None):
    if fields is None: fields=list(dict.fromkeys(k for r in rows for k in r))
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore",delimiter=";")
        writer.writeheader();writer.writerows(rows)

def mean(values):
    v=[x for x in values if isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)]
    return round(statistics.mean(v),6) if v else None

def percentile(values,p):
    v=sorted(x for x in values if isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x))
    return round(v[max(0,math.ceil(len(v)*p)-1)],6) if v else None

def summary(rows):
    ok=[r for r in rows if not r.get("error")]
    positive=[r for r in ok if r.get("tipo")!="abstencion"]
    indexed=[r for r in positive if r.get("objetivos")==r.get("objetivos_indexados")]
    negative=[r for r in ok if r.get("tipo")=="abstencion"]
    direct=sum(r.get("citas_directas") or 0 for r in ok)
    invalid=sum(r.get("citas_no_validadas") or 0 for r in ok)
    rem=sum(r.get("remisiones_documentadas") or 0 for r in ok)
    return {"ejecutadas":len(rows),"sin_error_ejecucion":len(ok),"errores":len(rows)-len(ok),
            "positivas_ejecutadas":len(positive),
            "positivas_con_todos_objetivos_indexados":len(indexed),
            "cobertura_objetivos_macro_todas_positivas":mean([r["cobertura_recuperacion"] for r in positive]),
            "cobertura_objetivos_macro_completamente_indexadas":mean([r["cobertura_recuperacion"] for r in indexed]),
            "proporcion_consultas_con_todos_objetivos_recuperados":fraction([r["cobertura_recuperacion"]==1 for r in positive]),
            "cobertura_objetivos_fuentes_respuesta_macro":mean([r.get("cobertura_fuentes_respuesta") for r in positive]),
            "fraccion_fragmentos_objetivo_macro":mean([r["fraccion_fragmentos_objetivo"] for r in positive]),
            "senales_lexicas_macro":mean([r.get("conceptos_en_respuesta") for r in positive]),
            "citas_directas_localizadas":direct,"citas_no_validadas":invalid,"remisiones_documentadas":rem,
            "menciones_documentales_separadas":sum(r.get("menciones_documentales") or 0 for r in ok),
            "respuestas_con_fin_length":sum(r.get("fin_generacion")=="length" for r in ok),
            "proporcion_citas_directas_localizadas":direct/(direct+invalid) if direct+invalid else None,
            "control_negativo":[{"id":r["id"],"estado":r["control_negativo"]} for r in negative],
            "latencia_recuperacion_media_s":mean([r.get("retrieval_seconds") for r in ok]),
            "latencia_recuperacion_p95_s":percentile([r.get("retrieval_seconds") for r in ok],.95),
            "latencia_motor_total_media_s":mean([r.get("total_seconds") for r in ok]),
            "latencia_motor_total_p95_s":percentile([r.get("total_seconds") for r in ok],.95),
            "latencia_evaluador_media_s":mean([r.get("elapsed_seconds") for r in ok]),
            "latencia_evaluador_p50_s":percentile([r.get("elapsed_seconds") for r in ok],.50),
            "latencia_evaluador_p95_s":percentile([r.get("elapsed_seconds") for r in ok],.95),
            "latencia_generacion_media_s":mean([r.get("generation_seconds") for r in ok]),
            "llamadas_llm_confirmadas":sum(r.get("llm_usado") is True for r in ok),
            "exactitud_semantica":None,"precision_relevancia_real":None,
            "nota":"Objetivos mínimos y señales léxicas, no relevancia exhaustiva ni verificación semántica. Citas interpretativas y encabezados oficiales validados por metadatos; menciones literales de anexos contabilizadas por separado. El denominador de citas no es directamente comparable con V11.1."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fase",choices=("recuperacion","completa"),default="recuperacion")
    p.add_argument("--modo",choices=("auto","fast","deep"),default="auto")
    p.add_argument("--piloto",action="store_true",help="12 preguntas representativas")
    p.add_argument("--ids",nargs="+",help="IDs específicos, por ejemplo P01 P08")
    p.add_argument("--banco",type=Path,default=HERE/"banco_50_rag.json")
    p.add_argument("--db",default=os.getenv("RAG_CHROMA_DIR",DB_DEFAULT))
    p.add_argument("--salida",type=Path,default=HERE/"resultados_evaluacion")
    p.add_argument("--top-k",type=int,default=None)
    a=p.parse_args()
    if a.top_k is not None and a.top_k<1: p.error("--top-k debe ser positivo")
    if a.piloto and a.ids: p.error("Elegir --piloto o --ids, no ambos")
    bank=json.loads(a.banco.read_text(encoding="utf-8-sig"))["preguntas"]
    ids=a.ids or (PILOT if a.piloto else None)
    if ids:
        unknown=set(ids)-{x["id"] for x in bank}
        if unknown: p.error(f"IDs desconocidos: {sorted(unknown)}")
        bank=[x for x in bank if x["id"] in ids]
    if not bank: p.error("No hay preguntas seleccionadas")
    if not Path(a.db).is_dir(): raise FileNotFoundError("No existe directorio ChromaDB. No se creará colección.")
    import chromadb
    import rag
    col=chromadb.PersistentClient(path=a.db).get_collection(COLLECTION)
    initial=col.count()
    inventory=col.get(include=["metadatas"])
    index_sources=[metadata_source(m or {},i) for i,m in zip(inventory["ids"],inventory["metadatas"])]
    root=a.salida/(datetime.now().strftime("%Y%m%d_%H%M%S_%f")+"_"+a.fase+"_"+a.modo)
    root.mkdir(parents=True,exist_ok=False)
    top_k=a.top_k or rag.TOP_K
    manifest={"fase":a.fase,"modo_solicitado":a.modo,"rag_version":getattr(rag,"VERSION",None),
              "top_k":top_k,"preguntas_programadas":len(bank),"ids":[c["id"] for c in bank],
              "banco_sha256":sha256(a.banco),"rag_sha256":sha256(rag.__file__),
              "coleccion":COLLECTION,"ruta_bd":a.db,"fragmentos_iniciales":initial,
              "modelos":{"chat_default":rag.CHAT_MODEL,"embeddings":rag.EMBED_MODEL},
              "inventario_ids_sha256":hashlib.sha256("\n".join(sorted(inventory["ids"])).encode()).hexdigest(),
              "hora_inicio_local":datetime.now().isoformat()}
    write_json(root/"configuracion.json",manifest)
    rows=[]
    human=[]
    print(f"RAG {manifest['rag_version']} | {initial} fragmentos | {len(bank)} preguntas | {a.fase}",flush=True)
    print("Salida:",root,flush=True)
    try:
        with (root/"detalles.jsonl").open("w",encoding="utf-8") as detail_file:
            for i,c in enumerate(bank,1):
                print(f"[{i}/{len(bank)}] {c['id']} {c['categoria']}: {c['pregunta']}",flush=True)
                started=time.perf_counter()
                try:
                    if a.fase=="recuperacion":
                        result=rag.retrieve_context(c["pregunta"],col,top_k)
                        raw_fragments=result["fragments"]
                        used_fragments=[]
                        row,detail=score(c,sources_from_fragments(raw_fragments),[],index_sources)
                        row["retrieval_seconds"]=result.get("retrieval_seconds")
                        row["modo_recuperacion"]=result.get("retrieval_mode")
                        extra={"retrieval_details":result.get("retrieval_details"),"fragmentos_recuperados":raw_fragments}
                    else:
                        result=rag.ask(c["pregunta"],col,top_k=top_k,mode=a.modo)
                        raw_fragments=result.get("all_fragments",result.get("fragments",[]))
                        used_fragments=result.get("fragments",[])
                        used=result.get("sources") or sources_from_fragments(used_fragments)
                        row,detail=score(c,sources_from_fragments(raw_fragments),used,index_sources,result)
                        row.update({k:v for k,v in (result.get("metrics") or {}).items() if isinstance(v,(int,float))})
                        row["modo_recuperacion"]=result.get("retrieval_mode")
                        # Guardar respuesta y evidencia efectivamente publicada o empleada, no sólo IDs.
                        extra={k:result.get(k) for k in ("answer","practical_answer","official_evidence","sources","metrics","citation_validation","technical_validation","legal_consistency","verification_status","response_mode","generation_profile","matrix_validation","documentary_references","citation_scope","rag_version","omitted_fragments")}
                        extra["fragmentos_en_fuentes_respuesta"]=used_fragments
                        extra["fuentes_recuperadas_brutas"]=sources_from_fragments(raw_fragments)
                        human.append({"id":c["id"],"categoria":c["categoria"],"pregunta":c["pregunta"],
                                      "criterio_revision":c["criterio_revision"],
                                      "correctitud_0_1_2":"","fidelidad_0_1_2":"","completitud_0_1_2":"",
                                      "distincion_fuentes_0_1_2":"","revisor":"","observaciones":""})
                    row["elapsed_seconds"]=round(time.perf_counter()-started,6)
                    payload={"pregunta":c,"metricas":row,"detalle":detail,"resultado":extra}
                    print("  ",row["estado_recuperacion"]," | ",row["elapsed_seconds"],"s",flush=True)
                except Exception as exc:
                    row={"id":c["id"],"categoria":c["categoria"],"tipo":c["tipo"],"pregunta":c["pregunta"],"error":f"{type(exc).__name__}: {exc}","elapsed_seconds":round(time.perf_counter()-started,6)}
                    payload={"pregunta":c,"metricas":row}
                    print("  ERROR:",row["error"],flush=True)
                rows.append(row)
                detail_file.write(json.dumps(payload,ensure_ascii=False,default=str)+"\n")
                detail_file.flush()
    except KeyboardInterrupt:
        print("\nEjecución interrumpida; se guardarán las consultas terminadas.",flush=True)
    finally:
        final=col.count()
        manifest.update(fragmentos_finales=final,conteo_conservado=final==initial,hora_fin_local=datetime.now().isoformat(),preguntas_terminadas=len(rows))
        write_json(root/"configuracion.json",manifest)
        write_csv(root/"resultados.csv",rows)
        if human: write_csv(root/"revision_manual.csv",human)
        groups=defaultdict(list)
        modes=defaultdict(list)
        for r in rows:
            groups[r["categoria"]].append(r)
            modes[r.get("modo_respuesta") or ("recuperacion" if a.fase=="recuperacion" else "sin_modo")].append(r)
        report={"general":summary(rows),"por_categoria":{k:summary(v) for k,v in groups.items()},"por_ruta":{k:summary(v) for k,v in modes.items()},"configuracion":manifest}
        write_json(root/"resumen.json",report)
        print(json.dumps(report["general"],ensure_ascii=False,indent=2))
        print(f"Fragmentos: {initial} -> {final} | Resultados: {root}",flush=True)
        if final!=initial: print("ADVERTENCIA: cambió el conteo durante la ejecución; revisar procesos concurrentes.",flush=True)
    if len(rows)!=len(bank) or any(r.get("error") for r in rows): raise SystemExit(1)

if __name__=="__main__":
    main()
