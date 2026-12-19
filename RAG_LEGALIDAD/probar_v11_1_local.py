"""Prueba local de CompraFácil: únicamente lectura de la colección existente."""
import argparse
import json
import os
from pathlib import Path

import chromadb
from rag import ask, VERSION

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("auto", "fast", "deep"), default="auto")
    p.add_argument("--db", default=os.getenv("RAG_CHROMA_DIR", r"C:\RAG_LEGALIDAD_DB\chroma_db"))
    args = p.parse_args()
    if not Path(args.db).is_dir():
        raise FileNotFoundError("No existe el directorio indicado. No se creará una colección nueva.")
    collection = chromadb.PersistentClient(path=args.db).get_collection("legalidad_proteccion_informacion")
    count = collection.count()
    question = ("Explica el caso de uso documentado de LFPDPPP: LFPDPPP–México_casodeuso.md. "
                "Identifica escenario, riesgos, fundamento, acciones, controles y evidencias propuestas. "
                "Distingue fuente oficial y caso académico.")
    result = ask(question, collection, mode=args.mode)
    print("RAG:", VERSION)
    print(result.get("practical_answer") or result["answer"])
    print("\n=== DIAGNOSTICO ===")
    print(json.dumps({k:result.get(k) for k in ("response_mode","generation_model","metrics","matrix_validation","verification_status","generation_profile")}, ensure_ascii=False, indent=2))
    print("Resumen de citas:", result.get("citation_validation", {}).get("summary"))
    print("Fragmentos iniciales:", count)
    print("Fragmentos finales:", collection.count())
    assert collection.count() == count, "El conteo de la colección cambió."
    if result.get("matrix_validation"):
        print("Matriz:",len(result["case_matrix"]), "filas de",result["matrix_validation"]["filas_previstas"])
    else:
        print("La consulta no activó la matriz. Verificar nombre del caso y contenido del índice.")
    if args.mode != "deep" and result.get("response_mode") != "documental_matriz":
        raise SystemExit("La ruta documental esperada no se activó; revisar diagnóstico.")

if __name__ == "__main__":
    main()
