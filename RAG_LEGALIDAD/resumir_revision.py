"""Resumen de la rúbrica manual: no requiere ChromaDB ni Ollama."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean

FIELDS=("correctitud_0_1_2","fidelidad_0_1_2","completitud_0_1_2","distincion_fuentes_0_1_2")

def calculate(rows):
    complete=[]; pending=[]
    for row in rows:
        vals=[]
        for field in FIELDS:
            v=(row.get(field) or "").strip()
            if v and v not in {"0","1","2"}:
                raise ValueError(f"{row['id']}: {field} debe ser 0, 1, 2 o vacío")
            vals.append(int(v) if v else None)
        if None in vals or not (row.get("revisor") or "").strip():
            pending.append(row["id"]);continue
        complete.append((row["id"],vals))
    return {"preguntas_en_plantilla":len(rows),"revisadas_completas":len(complete),"pendientes":pending,
            "puntaje_global_sobre_100":round(mean(sum(v)/8*100 for _,v in complete),2) if complete else None,
            "por_criterio_sobre_100":{f:round(mean(v[i]/2*100 for _,v in complete),2) if complete else None for i,f in enumerate(FIELDS)},
            "nota":"Puntuaciones humanas, no estimaciones automáticas. Sólo incluye filas completas y con revisor."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    a=p.parse_args()
    with a.csv.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f,delimiter=";"))
    result=calculate(rows)
    out=a.csv.with_name("resumen_revision_manual.json")
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print("Guardado:",out)
