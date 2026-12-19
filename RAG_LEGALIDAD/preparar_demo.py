"""Verificar y empaquetar en privado la base ChromaDB evaluada. No modifica el índice."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zipfile

COLLECTION = "legalidad_proteccion_informacion"
EXPECTED_COUNT = 2038
EXPECTED_HASH = "843bb3c4c36ec41bd7bb2b77dbc4066201977cc2a036967cab9ca97c7c940630"
DEFAULT = r"C:\RAG_LEGALIDAD_DB\chroma_db"

def verify_index(db: Path, expected_count=EXPECTED_COUNT, expected_hash=EXPECTED_HASH):
    file = db / "chroma.sqlite3"
    if not file.is_file():
        raise FileNotFoundError(f"No existe {file}. Indica la ruta real de la base evaluada.")
    wal = db / "chroma.sqlite3-wal"
    if wal.exists() and wal.stat().st_size:
        raise RuntimeError("Hay un WAL no vacío. Cierra todos los procesos que usan ChromaDB antes de copiar. No borres el WAL.")
    # URI de sólo lectura e inmutable: no inicia Chroma ni ejecuta migraciones.
    conn = sqlite3.connect(file.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        rows = conn.execute("SELECT id,dimension FROM collections WHERE name=?", (COLLECTION,)).fetchall()
        if len(rows) != 1:
            raise RuntimeError("No se encontró una única colección esperada.")
        cid, dim = rows[0]
        ids = [row[0] for row in conn.execute(
            "SELECT e.embedding_id FROM embeddings e JOIN segments s ON e.segment_id=s.id "
            "WHERE s.collection=? AND s.scope='METADATA'", (cid,))]
    finally:
        conn.close()
    fingerprint = hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()
    if dim != 768 or len(ids) != expected_count or len(set(ids)) != expected_count or fingerprint != expected_hash:
        raise RuntimeError(f"Índice distinto al evaluado: {len(ids)} fragmentos, dimensión {dim}, hash {fingerprint}. No se copiará.")
    return {"coleccion": COLLECTION, "fragmentos": len(ids), "dimension": dim, "inventario_ids_sha256": fingerprint,
            "nota": "Coincidencia de IDs con evaluación V11.2; no certifica contenido ni índice HNSW."}

def tree(db):
    files = {}
    for p in db.rglob("*"):
        if p.is_symlink():
            raise RuntimeError(f"No se archivan enlaces simbólicos: {p.name}")
        if p.is_file():
            st=p.stat()
            files[p.relative_to(db)] = (st.st_size, st.st_mtime_ns)
    return files

def package_index(db: Path, dest: Path, expected_count=EXPECTED_COUNT, expected_hash=EXPECTED_HASH):
    db, dest = db.resolve(), dest.resolve()
    if dest == db or db in dest.parents:
        raise ValueError("El ZIP debe estar fuera del directorio de la base.")
    if dest.suffix.lower() != ".zip" or dest.exists():
        raise FileExistsError("Indica un ZIP nuevo; no se sobrescribirá ningún archivo.")
    info=verify_index(db,expected_count,expected_hash)
    before=tree(db)
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Archivo provisional en el mismo directorio; se retira si falla la copia.
    fd, name = tempfile.mkstemp(prefix=".demo-", suffix=".tmp", dir=dest.parent)
    os.close(fd)
    tmp=Path(name)
    try:
        with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for rel in sorted(before):
                z.write(db/rel, (Path("chroma_db")/rel).as_posix())
            z.writestr("manifest_indice.json",json.dumps(info,ensure_ascii=False,indent=2))
        if tree(db)!=before or verify_index(db,expected_count,expected_hash)!=info:
            raise RuntimeError("La base cambió durante el empaquetado. Cierra todos los procesos y vuelve a intentar.")
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None: raise RuntimeError("ZIP dañado.")
        # 'xb' impide sobrescribir un destino que aparezca durante el proceso.
        try:
            with dest.open("xb") as target, tmp.open("rb") as source:
                import shutil
                shutil.copyfileobj(source,target)
        except FileExistsError:
            raise
        except Exception:
            if dest.exists(): dest.unlink()
            raise
    finally:
        tmp.unlink(missing_ok=True)
    return info

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,default=Path(os.getenv("RAG_CHROMA_DIR",DEFAULT)))
    p.add_argument("--salida",type=Path,help="ZIP privado nuevo, fuera de la base")
    args=p.parse_args()
    info = package_index(args.db,args.salida) if args.salida else verify_index(args.db)
    print(json.dumps(info,ensure_ascii=False,indent=2))
    if args.salida:
        print("ZIP privado creado:",args.salida.resolve())
        print("Contiene documentos indexados. No subir a GitHub.")
    else:
        print("Inventario evaluado localizado. Comprueba consulta real con probar_v11_1_local.py.")
if __name__=="__main__":
    main()
