
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rag_config import DOCS_DIR, VECTOR_DB_DIR
from rag_utils import chunk_markdown, get_embedding_model, get_or_create_collection, log


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Vega Finans RAG doküman indeksleyici")
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=DOCS_DIR,
        help="Markdown dosyalarının bulunduğu klasör (varsayılan: %(default)s)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Embedding üretiminde kullanılacak batch boyutu (varsayılan: 32)",
    )
    return parser.parse_args()


def load_document_paths(docs_dir: Path) -> list[Path]:
    if not docs_dir.exists():
        raise FileNotFoundError(f"Docs klasörü bulunamadı: {docs_dir}")

    doc_files = sorted(docs_dir.glob("*.md"))

    if not doc_files:
        raise FileNotFoundError(f"'{docs_dir}' içinde Markdown dosyası bulunamadı.")

    return doc_files


def build_chunks(doc_files: list[Path]) -> tuple[list[str], list[dict], list[str]]:

    documents: list[str] = []
    metadatas: list[dict] = []
    ids: list[str] = []

    for file_path in doc_files:
        text = file_path.read_text(encoding="utf-8")
        chunks = chunk_markdown(text)

        log.info(
            "%-40s | %6d karakter | %3d chunk",
            file_path.name,
            len(text),
            len(chunks),
        )

        if not chunks:
            log.warning("  -> '%s' dosyasından kullanılabilir chunk çıkmadı.", file_path.name)

        for index, chunk in enumerate(chunks):
            documents.append(chunk["text"])
            metadatas.append(
                {
                    "source": file_path.name,
                    "chunk_index": index,
                    "section": chunk["section"],
                    "document_type": "markdown",
                }
            )
            ids.append(f"{file_path.stem}_{index}")

    return documents, metadatas, ids


def main() -> int:
    args = parse_args()

    log.info("=" * 60)
    log.info("VEGA FİNANS - RAG INGEST")
    log.info("=" * 60)

    try:
        doc_files = load_document_paths(args.docs_dir)
    except FileNotFoundError as exc:
        log.error(str(exc))
        return 1

    log.info("Doküman sayısı: %d", len(doc_files))
    for file in doc_files:
        log.info("  - %s", file.name)

    documents, metadatas, ids = build_chunks(doc_files)

    if not documents:
        log.error("Hiçbir dosyadan kullanılabilir chunk üretilemedi, işlem durduruluyor.")
        return 1

    log.info("-" * 60)
    log.info("Toplam chunk: %d", len(documents))
    log.info("-" * 60)

    model = get_embedding_model()

    log.info("Embedding'ler oluşturuluyor (batch_size=%d)...", args.batch_size)
    embeddings = model.encode(
        documents,
        batch_size=args.batch_size,
        normalize_embeddings=True,
        show_progress_bar=True,
    )

    log.info("Vector database'e kaydediliyor...")
    collection = get_or_create_collection(recreate=True)
    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings.tolist(),
    )

    log.info("=" * 60)
    log.info("RAG INGEST TAMAMLANDI")
    log.info("=" * 60)
    log.info("Doküman sayısı : %d", len(doc_files))
    log.info("Chunk sayısı   : %d", len(documents))
    log.info("Vector DB      : %s", VECTOR_DB_DIR)
    log.info("Collection     : %s", collection.name)

    return 0


if __name__ == "__main__":
    sys.exit(main())