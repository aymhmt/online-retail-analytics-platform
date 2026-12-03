
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Any

from generator import generate_answer
from rag_config import RETRIEVAL
from rag_utils import (
    get_embedding_model,
    get_or_create_collection,
    log,
)

RETAIL_LENS_NAME = "RETAILLENS AI ASİSTANI"

DEFAULT_TOP_K = RETRIEVAL.top_k

MAX_CONTEXT_DOCUMENTS = 12

NO_DOCUMENT_MESSAGE = (
    "Bu soruyla ilgili yeterli doküman bulunamadı."
)

AI_ERROR_MESSAGE = (
    "AI servisi şu anda cevap üretemiyor. "
    "Lütfen daha sonra tekrar deneyin."
)

RETRIEVAL_ERROR_MESSAGE = (
    "Doküman arama işlemi sırasında bir hata oluştu."
)


@dataclass(frozen=True, slots=True)
class RetrievalResult:

    document: str
    metadata: dict[str, Any]
    distance: float

    @property
    def source(self) -> str:

        value = self.metadata.get(
            "source",
            "Bilinmeyen kaynak",
        )

        return str(value)

    @property
    def section(self) -> str:

        value = self.metadata.get(
            "section",
            "Bilinmeyen bölüm",
        )

        return str(value)

    @property
    def chunk_index(self) -> str:

        value = self.metadata.get(
            "chunk_index",
            "-",
        )

        return str(value)


def validate_query(query: str) -> str:

    cleaned_query = query.strip()

    if not cleaned_query:
        raise ValueError(
            "Sorgu boş olamaz."
        )

    return cleaned_query


def validate_top_k(top_k: int) -> int:

    if top_k <= 0:
        raise ValueError(
            "top_k değeri 0'dan büyük olmalıdır."
        )

    if top_k > MAX_CONTEXT_DOCUMENTS:
        log.warning(
            "top_k=%s çok yüksek. "
            "Maksimum %s kullanılacak.",
            top_k,
            MAX_CONTEXT_DOCUMENTS,
        )

        return MAX_CONTEXT_DOCUMENTS

    return top_k


def search(
    query: str,
    top_k: int = DEFAULT_TOP_K,
) -> list[RetrievalResult]:

    query = validate_query(query)
    top_k = validate_top_k(top_k)

    log.info(
        "Retrieval başlatılıyor | top_k=%s",
        top_k,
    )

    model = get_embedding_model()
    collection = get_or_create_collection()

    query_embedding = model.encode(
        query,
        normalize_embeddings=True,
    )

    raw = collection.query(
        query_embeddings=[
            query_embedding.tolist()
        ],
        n_results=top_k,
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
    )

    documents = (
        raw.get("documents") or [[]]
    )

    metadatas = (
        raw.get("metadatas") or [[]]
    )

    distances = (
        raw.get("distances") or [[]]
    )

    documents = documents[0] if documents else []
    metadatas = metadatas[0] if metadatas else []
    distances = distances[0] if distances else []

    results: list[RetrievalResult] = []

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances,
    ):

        if not document:
            continue

        metadata = metadata or {}

        try:
            distance_value = float(distance)

        except (
            TypeError,
            ValueError,
        ):
            log.warning(
                "Geçersiz distance değeri atlandı: %r",
                distance,
            )

            continue

        if (
            RETRIEVAL.max_distance is not None
            and distance_value > RETRIEVAL.max_distance
        ):
            continue

        results.append(
            RetrievalResult(
                document=str(document),
                metadata=dict(metadata),
                distance=distance_value,
            )
        )

    log.info(
        "Retrieval tamamlandı | "
        "bulunan=%s | "
        "filtrelenen=%s",
        len(documents),
        len(results),
    )

    return results

def build_context(
    results: list[RetrievalResult],
) -> str:

    if not results:
        return NO_DOCUMENT_MESSAGE

    context_parts: list[str] = []

    for index, result in enumerate(
        results,
        start=1,
    ):

        context_parts.append(
            (
                f"[KAYNAK {index}]\n"
                f"Dosya: {result.source}\n"
                f"Bölüm: {result.section}\n"
                f"Chunk: {result.chunk_index}\n\n"
                f"{result.document}"
            )
        )

    return "\n\n".join(context_parts)


def get_unique_sources(
    results: list[RetrievalResult],
) -> list[str]:

    sources: list[str] = []
    seen: set[str] = set()

    for result in results:

        source = result.source

        if source in seen:
            continue

        seen.add(source)
        sources.append(source)

    return sources

def parse_args() -> argparse.Namespace:
    """
    CLI argümanlarını oluşturur.
    """

    parser = argparse.ArgumentParser(
        description=(
            "RetailLens perakende analitiği "
            "RAG asistanı."
        )
    )

    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help=(
            "Kullanıcı sorusu. "
            "Verilmezse terminalden alınır."
        ),
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K,
        help=(
            "Retrieval sırasında kullanılacak "
            "maksimum doküman sayısı."
        ),
    )

    return parser.parse_args()


def get_query(
    provided_query: str | None,
) -> str:

    if provided_query is not None:
        return validate_query(provided_query)

    return validate_query(
        input("\nSorunuzu yazın: ")
    )


def print_header() -> None:

    print()
    print("=" * 70)
    print(RETAIL_LENS_NAME)
    print("=" * 70)


def print_answer(
    answer: str,
) -> None:

    cleaned_answer = answer.strip()

    if not cleaned_answer:
        return

    print()
    print(cleaned_answer)


def print_sources(
    results: list[RetrievalResult],
) -> None:

    sources = get_unique_sources(results)

    if not sources:
        return

    print()
    print("-" * 70)
    print("KAYNAKLAR")

    for source in sources:
        print(f"- {source}")

    print("-" * 70)


def run(
    query: str,
    top_k: int,
) -> int:

    try:

        results = search(
            query=query,
            top_k=top_k,
        )

    except ValueError as exc:

        log.error(
            "Geçersiz sorgu: %s",
            exc,
        )

        print(
            f"\nHata: {exc}"
        )

        return 1

    except Exception:

        log.exception(
            "Retrieval sırasında beklenmeyen hata."
        )

        print(
            f"\n{RETRIEVAL_ERROR_MESSAGE}"
        )

        return 1

    if not results:

        log.warning(
            "Retrieval sonucu bulunamadı."
        )

        print()
        print(NO_DOCUMENT_MESSAGE)

        return 0

    context = build_context(
        results
    )

    try:

        log.info(
            "LLM cevap üretimi başlatılıyor."
        )

        answer = generate_answer(
            question=query,
            context=context,
        )

    except Exception:

        log.exception(
            "LLM cevap üretimi başarısız."
        )

        print()
        print(AI_ERROR_MESSAGE)

        return 1

    if not answer or not answer.strip():

        log.error(
            "LLM boş cevap döndürdü."
        )

        print()
        print(AI_ERROR_MESSAGE)

        return 1

    print_answer(answer)

    print_sources(
        results
    )

    log.info(
        "RAG pipeline başarıyla tamamlandı."
    )

    return 0


def main() -> int:

    try:

        args = parse_args()

        query = get_query(
            args.query
        )

        print_header()

        print(
            "\nCevap hazırlanıyor..."
        )

        return run(
            query=query,
            top_k=args.top_k,
        )

    except KeyboardInterrupt:

        print(
            "\n\nİşlem kullanıcı tarafından "
            "iptal edildi."
        )

        return 130

    except EOFError:

        print(
            "\n\nGirdi alınamadı."
        )

        return 1

    except ValueError as exc:

        print(
            f"\nHata: {exc}"
        )

        return 1

    except Exception:

        log.exception(
            "Uygulama beklenmeyen "
            "bir hata nedeniyle sonlandı."
        )

        print(
            "\nBeklenmeyen bir hata oluştu."
        )

        return 1

if __name__ == "__main__":
    sys.exit(main())