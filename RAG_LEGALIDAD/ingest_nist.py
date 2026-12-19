from pathlib import Path
from collections import Counter
import hashlib
import re
import time

import chromadb
import requests
from config import CHROMA_DIR, COLLECTION_NAME, OLLAMA_URL, EMBED_MODEL


ROOT = Path(__file__).resolve().parent

NIST_DIR = ROOT / "data" / "fuentes_oficiales" / "NIST"









CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
BATCH_SIZE = 16

DOCUMENTS = [
    {
        "file": "NIST_AI_600-1.md",
        "framework": "NIST AI 600-1",
        "language": "en"
    },
    {
        "file": "NIST_AI_RMF_1.0.md",
        "framework": "NIST AI RMF 1.0",
        "language": "en"
    },
    {
        "file": "NIST_Privacy_Framework_1.0.md",
        "framework": "NIST Privacy Framework",
        "language": "en"
    }
]


def split_text(text):

    text = text.strip()
    chunks = []
    start = 0

    while start < len(text):

        end = min(start + CHUNK_SIZE, len(text))

        if end < len(text):

            boundary = text.rfind(
                " ",
                start + CHUNK_SIZE // 2,
                end
            )

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(start + 1, end - CHUNK_OVERLAP)

    return chunks


def extract_pages(text):

    pattern = r"(?m)^## Pagina PDF (\d+)\s*$"

    parts = re.split(pattern, text)

    pages = []

    for i in range(1, len(parts), 2):

        page_number = int(parts[i])
        page_text = parts[i + 1].strip()

        if page_text:
            pages.append((page_number, page_text))

    return pages


def generate_embeddings(texts):

    response = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={
            "model": EMBED_MODEL,
            "input": texts
        },
        timeout=240
    )

    response.raise_for_status()

    embeddings = response.json()["embeddings"]

    if len(embeddings) != len(texts):
        raise RuntimeError(
            "Cantidad incorrecta de embeddings"
        )

    return embeddings


def prepare_document(document):

    path = NIST_DIR / document["file"]

    if not path.exists():
        raise FileNotFoundError(path)

    text = path.read_text(encoding="utf-8")

    pages = extract_pages(text)

    if not pages:
        raise RuntimeError(
            f"No se encontraron paginas en {path.name}"
        )

    records = []
    chunk_number = 0

    source = (
        "fuentes_oficiales/NIST/"
        + path.name
    )

    for page_number, page_text in pages:

        for chunk in split_text(page_text):

            identifier = hashlib.sha256(
                (
                    source
                    + "|"
                    + str(page_number)
                    + "|"
                    + str(chunk_number)
                    + "|"
                    + chunk
                ).encode("utf-8")
            ).hexdigest()

            records.append({
                "id": "nist_" + identifier,
                "text": chunk,
                "metadata": {
                    "source": source,
                    "normativa": document["framework"],
                    "origen": "fuentes_oficiales",
                    "tipo_documento": "marco_tecnico",
                    "jurisdiccion": "Internacional",
                    "idioma": document["language"],
                    "pagina": page_number,
                    "chunk": chunk_number,
                    "archivo_original": path.with_suffix(
                        ".pdf"
                    ).name
                }
            })

            chunk_number += 1

    print(
        document["framework"],
        "| Paginas:", len(pages),
        "| Fragmentos:", len(records)
    )

    return records


def main():

    started = time.perf_counter()

    print("=" * 80)
    print("INDEXACION INCREMENTAL NIST")
    print("=" * 80)

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = client.get_collection(
        COLLECTION_NAME
    )

    initial_count = collection.count()

    print("FRAGMENTOS INICIALES:", initial_count)

    print("\n=== PREPARACION DOCUMENTAL ===")

    records = []

    for document in DOCUMENTS:
        records.extend(
            prepare_document(document)
        )

    print("FRAGMENTOS PREPARADOS:", len(records))

    existing = collection.get(
        ids=[record["id"] for record in records],
        include=[]
    )

    existing_ids = set(existing["ids"])

    pending = [
        record for record in records
        if record["id"] not in existing_ids
    ]

    print("YA INDEXADOS:", len(existing_ids))
    print("NUEVOS FRAGMENTOS:", len(pending))

    if not pending:
        print("No hay fragmentos nuevos.")
        return

    print("\n=== VALIDACION DE EMBEDDINGS ===")

    sample = collection.get(
        limit=1,
        include=["embeddings"]
    )

    if len(sample["ids"]) == 0:
        raise RuntimeError(
            "La coleccion existente esta vacia"
        )

    expected_dimension = len(
        sample["embeddings"][0]
    )

    test_embedding = generate_embeddings(
        ["Validacion de compatibilidad NIST"]
    )[0]

    actual_dimension = len(test_embedding)

    print("DIMENSION EXISTENTE:", expected_dimension)
    print("DIMENSION NUEVA:", actual_dimension)

    if actual_dimension != expected_dimension:
        raise RuntimeError(
            "Modelo de embeddings incompatible"
        )

    print("\n=== INDEXACION ===")

    confirmation = input(
        "Escribe INDEXAR para incorporar los fragmentos: "
    )

    if confirmation.strip() != "INDEXAR":
        print("Operacion cancelada. Sin cambios.")
        return

    inserted = 0

    for start in range(0, len(pending), BATCH_SIZE):

        batch = pending[start:start + BATCH_SIZE]

        texts = [
            record["text"] for record in batch
        ]

        embeddings = generate_embeddings(texts)

        if any(
            len(e) != expected_dimension
            for e in embeddings
        ):
            raise RuntimeError(
                "Dimension incompatible en el lote"
            )

        collection.add(
            ids=[
                record["id"] for record in batch
            ],
            documents=texts,
            embeddings=embeddings,
            metadatas=[
                record["metadata"] for record in batch
            ]
        )

        inserted += len(batch)

        print(
            f"PROGRESO: {inserted}/{len(pending)}"
        )

    print("\n=== VALIDACION FINAL ===")

    final_count = collection.count()

    print("FRAGMENTOS INICIALES:", initial_count)
    print("FRAGMENTOS INCORPORADOS:", inserted)
    print("FRAGMENTOS FINALES:", final_count)

    print(
        "INTEGRIDAD DEL CONTEO:",
        final_count == initial_count + inserted
    )

    nist_data = collection.get(
        where={"origen": "fuentes_oficiales"},
        include=["metadatas"]
    )

    counts = Counter()

    for metadata in nist_data["metadatas"]:

        framework = metadata.get("normativa", "")

        if framework.startswith("NIST"):
            counts[framework] += 1

    print("\n=== FUENTES OFICIALES NIST ===")

    for framework, count in sorted(counts.items()):
        print(
            framework,
            "| Fragmentos:", count
        )

    elapsed = time.perf_counter() - started

    print(
        "\nTIEMPO TOTAL:",
        round(elapsed, 3),
        "segundos"
    )

    print("\nINDEXACION NIST FINALIZADA")


if __name__ == "__main__":
    main()

