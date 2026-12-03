from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = Path(
    os.environ.get("RETAIL_DOCS_DIR", str(BASE_DIR / "docs" / "retail"))
)
VECTOR_DB_DIR = Path(
    os.environ.get(
        "RETAIL_VECTOR_DB_DIR",
        str(BASE_DIR / "rag" / "retail_vectorstore"),
    )
)


COLLECTION_NAME = os.environ.get("RETAIL_COLLECTION_NAME", "retaillens_docs")
EMBEDDING_MODEL_NAME = os.environ.get("RETAIL_EMBEDDING_MODEL", "BAAI/bge-m3")
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def get_gemini_model() -> str:
    return os.environ.get("RETAIL_GEMINI_MODEL", DEFAULT_GEMINI_MODEL)


@dataclass(frozen=True)
class ChunkingConfig:

    min_chunk_chars: int = 80        
    min_content_chars: int = 50      
    max_chunk_chars: int = 1500      
    chunk_overlap_chars: int = 150  


@dataclass(frozen=True)
class RetrievalConfig:

    top_k: int = 12
    max_distance: float = 1.15


CHUNKING = ChunkingConfig()
RETRIEVAL = RetrievalConfig()