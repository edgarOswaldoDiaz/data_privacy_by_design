
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path

import chromadb

from config import DATA_DIR, COLLECTION_NAME, CHROMA_DIR
from src.repository import sync_repository
from src.loaders import load_documents
from src.chunking import split_text
from src.legal_chunking import split_legal_document
from src.ollama_client import check_ollama, embed_texts


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

OFFICIAL_DIR = DATA_DIR.parent / "fuentes_oficiales"
OFFICIAL_SOURCE_PREFIX = "fuentes_oficiales"

# Ruta ASCII de la base ChromaDB reconstruida y validada.


BATCH_SIZE = 24

# Únicamente estos cuatro documentos utilizan fragmentación jurídica.
LEGAL_SOURCE_SUFFIXES = (
    "/mexico/lfpdppp_2025_dof.md",
    "/mexico/lgpdppso_2025_dof.md",
    "/union_europea/rgpd_ue_2016_679.md",
    "/union_europea/ai_act_ue_2024_1689.md",
)


# ============================================================
# 2. IDENTIFICADORES Y METADATOS
# ============================================================

def generate_id(source: str, chunk_index: int, chunk: str) -> str:
    """
    Genera un identificador determinístico para cada fragmento.
    """

    raw = f"{source}:{chunk_index}:{chunk}"

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def normalize_metadata(metadata: dict) -> dict:
    """
    Convierte los metadatos a tipos compatibles con ChromaDB.
    """

    normalized = {}

    for key, value in metadata.items():

        if value is None:
            continue

        if isinstance(value, (str, int, float, bool)):
            normalized[key] = value
        else:
            normalized[key] = str(value)

    return normalized


def is_official_legal_source(source: str, origin: str) -> bool:
    """
    Determina si un documento corresponde a una de las cuatro
    normas oficiales que deben utilizar fragmentación jurídica.

    No clasifica como norma los documentos explicativos del repositorio.
    """

    if origin != "fuentes_oficiales":
        return False

    normalized_source = source.replace("\\", "/").lower()

    return normalized_source.endswith(LEGAL_SOURCE_SUFFIXES)


# ============================================================
# 3. CARGA DE DOCUMENTOS
# ============================================================

def load_repository_documents():

    print("\nCargando repositorio original...")

    if not DATA_DIR.exists():
        raise FileNotFoundError(
            f"No existe: {DATA_DIR}"
        )

    docs = load_documents(DATA_DIR)

    for doc in docs:
        doc["origen"] = "repositorio"

    print(
        f"Documentos del repositorio: {len(docs)}"
    )

    return docs


def load_official_documents():

    print("\nCargando fuentes oficiales...")

    if not OFFICIAL_DIR.exists():
        raise FileNotFoundError(
            f"No existe: {OFFICIAL_DIR}"
        )

    docs = load_documents(OFFICIAL_DIR)

    official_docs = []

    for doc in docs:

        source = doc["source"]

        if Path(source).suffix.lower() != ".md":
            continue

        enriched = dict(doc)

        enriched["source"] = (
            f"{OFFICIAL_SOURCE_PREFIX}/{source}"
        )

        enriched["origen"] = "fuentes_oficiales"

        official_docs.append(enriched)

    print(
        f"Documentos oficiales Markdown: {len(official_docs)}"
    )

    return official_docs


def load_all_documents():

    repository_docs = load_repository_documents()
    official_docs = load_official_documents()

    docs = repository_docs + official_docs

    if not docs:
        raise RuntimeError(
            "No se encontraron documentos."
        )

    sources = [
        doc["source"]
        for doc in docs
    ]

    if len(sources) != len(set(sources)):
        raise RuntimeError(
            "Se detectaron documentos con rutas source duplicadas."
        )

    for doc in docs:

        if not doc.get("text", "").strip():
            raise RuntimeError(
                f"Documento vacío: {doc.get('source')}"
            )

    return docs


# ============================================================
# 4. PREPARACIÓN DE FRAGMENTOS POR DOCUMENTO
# ============================================================

def prepare_records_by_source(docs):
    """
    Prepara los registros para ChromaDB.

    Documentos jurídicos oficiales:
        split_legal_document()

    Documentos generales:
        split_text()

    Los documentos explicativos que mencionan normas no se
    procesan como legislación.
    """

    records_by_source = defaultdict(list)

    total_legal_chunks = 0
    total_general_chunks = 0
    legal_documents = 0

    for doc in docs:

        source = doc["source"]
        text = doc.get("text", "").strip()
        origin = doc.get("origen", "")

        if not text:
            raise RuntimeError(
                f"Documento vacío: {source}"
            )

        # ----------------------------------------------------
        # 1. DETERMINAR EL TIPO DE FRAGMENTACIÓN
        # ----------------------------------------------------

        is_legal = is_official_legal_source(
            source,
            origin
        )

        if is_legal:

            legal_documents += 1

            legal_fragments = split_legal_document(text)

            if not legal_fragments:
                raise RuntimeError(
                    "No se pudieron identificar artículos "
                    f"en el documento jurídico: {source}. "
                    "No se aplicará fragmentación general "
                    "automáticamente."
                )

            chunks = [
                {
                    "text": fragment["text"],
                    "legal_metadata": {
                        "capitulo": fragment["capitulo"],
                        "articulo": fragment["articulo"],
                        "titulo_articulo": fragment["titulo_articulo"],
                        "parte_articulo": fragment["parte_articulo"]
                    }
                }
                for fragment in legal_fragments
            ]

            total_legal_chunks += len(chunks)

        else:

            general_fragments = split_text(text)

            chunks = [
                {
                    "text": chunk,
                    "legal_metadata": {}
                }
                for chunk in general_fragments
            ]

            total_general_chunks += len(chunks)

        if not chunks:
            raise RuntimeError(
                f"No se generaron fragmentos para: {source}"
            )

        # ----------------------------------------------------
        # 2. CONSTRUIR REGISTROS Y METADATOS
        # ----------------------------------------------------

        for index, chunk_data in enumerate(chunks):

            chunk_text = chunk_data["text"].strip()

            if not chunk_text:
                continue

            uid = generate_id(
                source,
                index,
                chunk_text
            )

            metadata = {
                key: value
                for key, value in doc.items()
                if key != "text"
            }

            metadata["chunk"] = index

            # Incorporar metadatos jurídicos.
            metadata.update(
                chunk_data["legal_metadata"]
            )

            metadata = normalize_metadata(metadata)

            if "source" not in metadata:
                raise RuntimeError(
                    f"Falta source en los metadatos: {source}"
                )

            records_by_source[source].append({
                "id": uid,
                "text": chunk_text,
                "metadata": metadata,
                "source": source
            })

    # --------------------------------------------------------
    # 3. VALIDAR IDENTIFICADORES
    # --------------------------------------------------------

    for source, records in records_by_source.items():

        ids = [
            record["id"]
            for record in records
        ]

        if len(ids) != len(set(ids)):
            raise RuntimeError(
                f"IDs duplicados en el documento: {source}"
            )

    # --------------------------------------------------------
    # 4. INFORME DE FRAGMENTACIÓN
    # --------------------------------------------------------

    total_chunks = (
        total_legal_chunks +
        total_general_chunks
    )

    print("\n" + "=" * 65)
    print("RESUMEN DE FRAGMENTACIÓN")
    print("=" * 65)

    print(
        f"Documentos jurídicos: {legal_documents}"
    )

    print(
        f"Fragmentos jurídicos: {total_legal_chunks}"
    )

    print(
        f"Fragmentos generales: {total_general_chunks}"
    )

    print(
        f"Total de fragmentos: {total_chunks}"
    )

    print("=" * 65)

    return dict(records_by_source)


# ============================================================
# 5. CHROMADB
# ============================================================

def get_existing_collection(client):

    try:

        return client.get_collection(
            name=COLLECTION_NAME
        )

    except Exception as exc:

        raise RuntimeError(
            f"No se pudo recuperar la colección "
            f"{COLLECTION_NAME}. "
            f"No se modificó ChromaDB. Detalle: {exc}"
        )


def get_existing_records(collection, source):

    result = collection.get(
        where={"source": source},
        include=["metadatas"]
    )

    existing = {}

    ids = result.get("ids", [])
    metadatas = result.get("metadatas") or []

    for index, uid in enumerate(ids):

        metadata = (
            metadatas[index]
            if index < len(metadatas)
            else {}
        )

        existing[uid] = metadata or {}

    return existing


# ============================================================
# 6. PLAN DE RECONCILIACIÓN
# ============================================================

def build_reconciliation_plan(collection, records_by_source):

    plan = []

    for source, records in sorted(
        records_by_source.items()
    ):

        existing = get_existing_records(
            collection,
            source
        )

        new_by_id = {
            record["id"]: record
            for record in records
        }

        existing_ids = set(existing)
        desired_ids = set(new_by_id)

        ids_to_insert = desired_ids - existing_ids
        ids_to_delete = existing_ids - desired_ids

        ids_to_update_metadata = set()

        for uid in desired_ids & existing_ids:

            desired_metadata = new_by_id[uid]["metadata"]

            if existing[uid] != desired_metadata:
                ids_to_update_metadata.add(uid)

        if not existing_ids:
            action = "DOCUMENTO NUEVO"

        elif ids_to_insert or ids_to_delete:
            action = "DOCUMENTO MODIFICADO"

        elif ids_to_update_metadata:
            action = "ACTUALIZAR METADATOS"

        else:
            action = "SIN CAMBIOS"

        plan.append({
            "source": source,
            "records": records,
            "existing_ids": existing_ids,
            "desired_ids": desired_ids,
            "ids_to_insert": ids_to_insert,
            "ids_to_delete": ids_to_delete,
            "ids_to_update_metadata": ids_to_update_metadata,
            "action": action
        })

    return plan


def print_plan(plan, initial_count):

    print("\n" + "=" * 75)
    print("PLAN DE RECONCILIACIÓN DOCUMENTAL")
    print("=" * 75)

    total_insert = 0
    total_delete = 0
    total_metadata = 0
    unchanged = 0

    for item in plan:

        insert_count = len(item["ids_to_insert"])
        delete_count = len(item["ids_to_delete"])
        metadata_count = len(
            item["ids_to_update_metadata"]
        )

        total_insert += insert_count
        total_delete += delete_count
        total_metadata += metadata_count

        if item["action"] == "SIN CAMBIOS":
            unchanged += 1

        print(
            f"\nDocumento: {item['source']}"
        )

        print(
            f"Estado: {item['action']}"
        )

        print(
            f"Fragmentos nuevos: {insert_count}"
        )

        print(
            f"Fragmentos obsoletos: {delete_count}"
        )

        print(
            f"Metadatos por actualizar: {metadata_count}"
        )

    print("\n" + "=" * 75)
    print("RESUMEN DEL PLAN")
    print("=" * 75)

    print(
        f"Documentos analizados: {len(plan)}"
    )

    print(
        f"Documentos sin cambios: {unchanged}"
    )

    print(
        f"Fragmentos por insertar: {total_insert}"
    )

    print(
        f"Fragmentos por retirar: {total_delete}"
    )

    print(
        f"Registros con metadatos por actualizar: {total_metadata}"
    )

    print(
        f"Fragmentos actuales en ChromaDB: {initial_count}"
    )

    print(
        "Total estimado después de reconciliar:",
        initial_count + total_insert - total_delete
    )

    print("=" * 75)


# ============================================================
# 7. GENERACIÓN DE EMBEDDINGS
# ============================================================

def generate_embeddings_for_records(records):

    all_vectors = []

    for start in range(
        0,
        len(records),
        BATCH_SIZE
    ):

        batch = records[
            start:start + BATCH_SIZE
        ]

        texts = [
            record["text"]
            for record in batch
        ]

        vectors = embed_texts(texts)

        if len(vectors) != len(batch):
            raise RuntimeError(
                "La cantidad de embeddings no coincide con el lote."
            )

        dimensions = {
            len(vector)
            for vector in vectors
        }

        if len(dimensions) != 1:
            raise RuntimeError(
                "Se detectaron dimensiones inconsistentes."
            )

        all_vectors.extend(vectors)

    if len(all_vectors) != len(records):
        raise RuntimeError(
            "La cantidad total de embeddings es incorrecta."
        )

    return all_vectors


# ============================================================
# 8. RECONCILIACIÓN SEGURA POR DOCUMENTO
# ============================================================

def reconcile_document(collection, item):

    source = item["source"]
    records = item["records"]

    insert_ids = item["ids_to_insert"]
    delete_ids = item["ids_to_delete"]
    metadata_ids = item["ids_to_update_metadata"]

    # No hacer nada si el documento no cambió.
    if not insert_ids and not delete_ids and not metadata_ids:

        print(
            f"[SIN CAMBIOS] {source}"
        )

        return

    # Preparar exclusivamente los fragmentos nuevos.
    new_records = [
        record
        for record in records
        if record["id"] in insert_ids
    ]

    # Generar todos los embeddings antes de modificar ChromaDB.
    vectors = generate_embeddings_for_records(
        new_records
    )

    # Primero insertar los fragmentos nuevos.
    for start in range(
        0,
        len(new_records),
        BATCH_SIZE
    ):

        batch = new_records[
            start:start + BATCH_SIZE
        ]

        batch_vectors = vectors[
            start:start + BATCH_SIZE
        ]

        collection.upsert(
            ids=[
                record["id"]
                for record in batch
            ],
            documents=[
                record["text"]
                for record in batch
            ],
            metadatas=[
                record["metadata"]
                for record in batch
            ],
            embeddings=batch_vectors
        )

    # Después actualizar los metadatos de fragmentos conservados.
    if metadata_ids:

        metadata_records = [
            record
            for record in records
            if record["id"] in metadata_ids
        ]

        collection.update(
            ids=[
                record["id"]
                for record in metadata_records
            ],
            metadatas=[
                record["metadata"]
                for record in metadata_records
            ]
        )

    # Finalmente retirar los fragmentos obsoletos.
    # Solo después de insertar correctamente los nuevos.
    if delete_ids:

        collection.delete(
            ids=list(delete_ids)
        )

    print(
        f"[RECONCILIADO] {source} | "
        f"Nuevos: {len(insert_ids)} | "
        f"Retirados: {len(delete_ids)} | "
        f"Metadatos: {len(metadata_ids)}"
    )


# ============================================================
# 9. DOCUMENTOS HISTÓRICOS NO PRESENTES
# ============================================================

def report_missing_sources(collection, current_sources):

    all_records = collection.get(
        include=["metadatas"]
    )

    historical_sources = set()

    for metadata in all_records.get("metadatas") or []:

        if metadata and metadata.get("source"):

            historical_sources.add(
                metadata["source"]
            )

    missing_sources = (
        historical_sources - current_sources
    )

    print("\n" + "=" * 75)
    print("FUENTES HISTÓRICAS NO PRESENTES EN LA CARGA ACTUAL")
    print("=" * 75)

    if not missing_sources:

        print(
            "No se detectaron fuentes históricas ausentes."
        )

    else:

        for source in sorted(missing_sources):

            print(
                f"[CONSERVAR Y REVISAR] {source}"
            )

    print(
        "\nEstas fuentes no serán eliminadas automáticamente."
    )


# ============================================================
# 10. RESUMEN DOCUMENTAL
# ============================================================

def print_document_summary(docs, records_by_source):

    total_records = sum(
        len(records)
        for records in records_by_source.values()
    )

    repository_count = sum(
        1
        for doc in docs
        if doc.get("origen") == "repositorio"
    )

    official_count = sum(
        1
        for doc in docs
        if doc.get("origen") == "fuentes_oficiales"
    )

    print("\nRESUMEN DOCUMENTAL")
    print("=" * 60)

    print(
        f"Documentos del repositorio: {repository_count}"
    )

    print(
        f"Fuentes oficiales: {official_count}"
    )

    print(
        f"Total de documentos: {len(docs)}"
    )

    print(
        f"Total de fragmentos: {total_records}"
    )

    tipos = sorted({
        doc.get(
            "tipo_documento",
            "No clasificado"
        )
        for doc in docs
    })

    print("\nClasificación documental:")

    for tipo in tipos:

        cantidad = sum(
            1
            for doc in docs
            if doc.get("tipo_documento") == tipo
        )

        print(
            f"  {tipo}: {cantidad}"
        )

    print("=" * 60)


# ============================================================
# 11. FUNCIÓN PRINCIPAL
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Ingesta incremental protegida del RAG Legalidad."
        )
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Aplica la reconciliación en ChromaDB."
    )

    parser.add_argument(
        "--sync",
        action="store_true",
        help="Sincroniza Git antes de procesar los documentos."
    )

    args = parser.parse_args()

    print("=" * 75)

    print(
        "RAG LEGALIDAD Y PROTECCIÓN DE LA INFORMACIÓN"
    )

    print(
        "INGESTA INCREMENTAL CON RECONCILIACIÓN DOCUMENTAL"
    )

    print("=" * 75)

    # --------------------------------------------------------
    # 1. VALIDAR RUTA DE CHROMADB
    # --------------------------------------------------------

    print("\nValidando ubicación de ChromaDB...")

    print(
        f"Ruta configurada: {CHROMA_DIR}"
    )

    if not CHROMA_DIR.exists():

        raise FileNotFoundError(
            f"No existe la base ChromaDB: {CHROMA_DIR}"
        )

    sqlite_file = CHROMA_DIR / "chroma.sqlite3"

    if not sqlite_file.exists():

        raise FileNotFoundError(
            f"No se encontró chroma.sqlite3 en: {CHROMA_DIR}"
        )

    print(
        "[OK] Base ChromaDB localizada."
    )

    # --------------------------------------------------------
    # 2. SINCRONIZACIÓN OPCIONAL
    # --------------------------------------------------------

    if args.sync:

        print("\nSincronizando repositorio...")

        print(
            sync_repository()
        )

    else:

        print(
            "\nSincronización Git omitida."
        )

    # --------------------------------------------------------
    # 3. CARGAR Y VALIDAR DOCUMENTOS
    # --------------------------------------------------------

    docs = load_all_documents()

    # --------------------------------------------------------
    # 4. PREPARAR FRAGMENTOS
    # --------------------------------------------------------

    records_by_source = prepare_records_by_source(
        docs
    )

    print_document_summary(
        docs,
        records_by_source
    )

    # --------------------------------------------------------
    # 5. CONECTAR CON CHROMADB
    # --------------------------------------------------------

    print("\nConectando con ChromaDB...")

    print(
        f"Directorio: {CHROMA_DIR}"
    )

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = get_existing_collection(
        client
    )

    initial_count = collection.count()

    print(
        f"Fragmentos iniciales: {initial_count}"
    )

    # --------------------------------------------------------
    # 6. CREAR PLAN DE RECONCILIACIÓN
    # --------------------------------------------------------

    plan = build_reconciliation_plan(
        collection,
        records_by_source
    )

    print_plan(
        plan,
        initial_count
    )

    # --------------------------------------------------------
    # 7. REPORTAR FUENTES HISTÓRICAS AUSENTES
    # --------------------------------------------------------

    report_missing_sources(
        collection,
        set(records_by_source)
    )

    # --------------------------------------------------------
    # 8. SIMULACIÓN PREDETERMINADA
    # --------------------------------------------------------

    if not args.apply:

        print("\n" + "=" * 75)

        print(
            "MODO SIMULACIÓN: NO SE MODIFICÓ CHROMADB"
        )

        print("=" * 75)

        print(
            "El plan se generó correctamente."
        )

        print(
            "No se insertaron, actualizaron ni eliminaron registros."
        )

        print(
            "La base de datos permanece sin cambios."
        )

        print("=" * 75)

        return

    # --------------------------------------------------------
    # 9. COMPROBAR OLLAMA ANTES DE APLICAR
    # --------------------------------------------------------

    print("\nVerificando Ollama...")

    models = check_ollama()

    print(
        "Modelos disponibles:",
        [
            model.get("name")
            for model in models
        ]
    )

    if not models:

        raise RuntimeError(
            "No se detectaron modelos disponibles en Ollama."
        )

    # --------------------------------------------------------
    # 10. APLICAR RECONCILIACIÓN
    # --------------------------------------------------------

    print("\nIniciando reconciliación...")

    for item in plan:

        reconcile_document(
            collection,
            item
        )

    # --------------------------------------------------------
    # 11. RESULTADO FINAL
    # --------------------------------------------------------

    final_count = collection.count()

    print("\n" + "=" * 75)

    print(
        "RECONCILIACIÓN FINALIZADA"
    )

    print("=" * 75)

    print(
        f"Fragmentos iniciales: {initial_count}"
    )

    print(
        f"Fragmentos finales: {final_count}"
    )

    print(
        f"Diferencia neta: {final_count - initial_count}"
    )

    print(
        f"Colección: {COLLECTION_NAME}"
    )

    print(
        f"Base: {CHROMA_DIR}"
    )

    print(
        "\nNo se eliminaron colecciones."
    )

    print(
        "Las fuentes históricas ausentes se conservaron."
    )

    print("=" * 75)


if __name__ == "__main__":
    main()
