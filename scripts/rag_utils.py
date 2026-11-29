from __future__ import annotations

import logging
import sys
from functools import lru_cache

import chromadb
from sentence_transformers import SentenceTransformer

from rag_config import CHUNKING, COLLECTION_NAME, EMBEDDING_MODEL_NAME, VECTOR_DB_DIR


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)-7s | %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


log = get_logger("finance_rag")

def _split_oversized_chunk(text: str, section: str) -> list[dict]:

    max_chars = CHUNKING.max_chunk_chars
    overlap = CHUNKING.chunk_overlap_chars

    if len(text) <= max_chars:
        return [{"text": text, "section": section}]

    pieces: list[dict] = []
    start = 0
    text_len = len(text)
    step = max(max_chars - overlap, 1)

    while start < text_len:
        end = min(start + max_chars, text_len)
        if end < text_len:
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        piece = text[start:end].strip()
        if piece:
            pieces.append({"text": piece, "section": section})

        if end >= text_len:
            break

        start = max(end - overlap, start + step)

    return pieces


def _is_chunk_worth_keeping(content: str) -> bool:
    if len(content) < CHUNKING.min_chunk_chars:
        return False

    content_without_headers = "\n".join(
        line for line in content.splitlines() if not line.strip().startswith("#")
    ).strip()

    return len(content_without_headers) >= CHUNKING.min_content_chars


def chunk_markdown(text: str) -> list[dict]:

    lines = text.splitlines()

    sections: list[tuple[str, list[str]]] = []
    current_section = "Genel"
    current_lines: list[str] = []

    def flush_section() -> None:
        if current_lines:
            sections.append((current_section, current_lines.copy()))

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("#"):
            flush_section()
            current_lines.clear()
            current_section = stripped.lstrip("#").strip()
            current_lines.append(stripped)
        else:
            current_lines.append(line)

    flush_section()

    chunks: list[dict] = []

    for section_title, section_lines in sections:
        section_text = "\n".join(section_lines).strip()
        if not section_text:
            continue

        paragraphs = [p.strip() for p in section_text.split("\n\n") if p.strip()]
        if not paragraphs:
            continue

        buffer = ""

        for paragraph in paragraphs:
            candidate = f"{buffer}\n\n{paragraph}".strip() if buffer else paragraph

            if len(candidate) <= CHUNKING.max_chunk_chars:
                buffer = candidate
                continue

            if buffer:
                chunks.extend(_split_oversized_chunk(buffer, section_title))
            buffer = paragraph

        if buffer:
            chunks.extend(_split_oversized_chunk(buffer, section_title))

    return [c for c in chunks if _is_chunk_worth_keeping(c["text"])]


@lru_cache(maxsize=1)


def get_embedding_model() -> SentenceTransformer:
    log.info("Embedding modeli yükleniyor: %s", EMBEDDING_MODEL_NAME)
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    log.info("Embedding modeli hazır.")
    return model

def get_chroma_client() -> chromadb.ClientAPI:
    VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(VECTOR_DB_DIR))


def get_or_create_collection(recreate: bool = False):
    client = get_chroma_client()

    if recreate:
        try:
            client.delete_collection(name=COLLECTION_NAME)
            log.info("Mevcut collection silindi: %s", COLLECTION_NAME)
        except Exception:
            pass
        return client.create_collection(name=COLLECTION_NAME)

    return client.get_or_create_collection(name=COLLECTION_NAME)

