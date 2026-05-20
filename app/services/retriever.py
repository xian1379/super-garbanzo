from __future__ import annotations

import math
import re
from collections import Counter

from app.models import DocumentChunk, SourceSnippet
from app.services.model_client import LLMGateway


def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]", text.lower())


def lexical_similarity(query: str, text: str) -> float:
    query_tokens = tokenize(query)
    text_tokens = tokenize(text)
    if not query_tokens or not text_tokens:
        return 0.0
    query_counts = Counter(query_tokens)
    text_counts = Counter(text_tokens)
    overlap = sum(min(query_counts[token], text_counts[token]) for token in query_counts)
    normalizer = math.sqrt(sum(query_counts.values()) * sum(text_counts.values()))
    if normalizer == 0:
        return 0.0
    return overlap / normalizer


class Retriever:
    def __init__(self, llm_gateway: LLMGateway) -> None:
        self.llm_gateway = llm_gateway

    def index_chunks(self, chunks: list[DocumentChunk], model_config) -> list[DocumentChunk]:
        if not chunks:
            return chunks
        if not getattr(model_config, "embedding_model", ""):
            return chunks
        try:
            embeddings = self.llm_gateway.embed([chunk.text for chunk in chunks], model_config)
        except Exception:
            return chunks
        return [
            chunk.model_copy(update={"embedding": embedding})
            for chunk, embedding in zip(chunks, embeddings, strict=False)
        ]

    def search(self, query: str, chunks: list[DocumentChunk], model_config, top_k: int = 5) -> list[SourceSnippet]:
        embedded_chunks = [chunk for chunk in chunks if chunk.embedding]
        if embedded_chunks and getattr(model_config, "embedding_model", ""):
            try:
                query_embedding = self.llm_gateway.embed([query], model_config)[0]
                ranked = sorted(
                    embedded_chunks,
                    key=lambda chunk: cosine_similarity(query_embedding, chunk.embedding or []),
                    reverse=True,
                )[:top_k]
                return [
                    SourceSnippet(
                        chunk_id=chunk.chunk_id,
                        file_name=chunk.file_name,
                        source_label=chunk.source_label,
                        text=chunk.text,
                        score=cosine_similarity(query_embedding, chunk.embedding or []),
                    )
                    for chunk in ranked
                ]
            except Exception:
                pass

        ranked = sorted(chunks, key=lambda chunk: lexical_similarity(query, chunk.text), reverse=True)
        results: list[SourceSnippet] = []
        for chunk in ranked:
            score = lexical_similarity(query, chunk.text)
            if score <= 0:
                continue
            results.append(
                SourceSnippet(
                    chunk_id=chunk.chunk_id,
                    file_name=chunk.file_name,
                    source_label=chunk.source_label,
                    text=chunk.text,
                    score=score,
                )
            )
            if len(results) >= top_k:
                break
        return results
