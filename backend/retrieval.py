import json

import numpy as np
from fastapi import HTTPException

from .database import supabase
from .documents import LOCAL_DOCUMENTS
from embeddings.embedder import model


def _local_retrieve(document_id: str, question: str, k: int = 5):
    document = LOCAL_DOCUMENTS.get(document_id)
    if not document:
        return []

    chunks = document.get("chunks", [])
    if not chunks:
        return []

    query_embedding = model.encode([question])[0]
    scored = []

    for chunk in chunks:
        chunk_embedding = np.array(chunk["embedding"])
        distance = np.linalg.norm(query_embedding - chunk_embedding)
        scored.append((distance, chunk))

    scored.sort(key=lambda item: item[0])
    return [chunk for _, chunk in scored[:k]]


def _parse_embedding(value):
    if isinstance(value, str):
        return np.array(json.loads(value), dtype=float)
    return np.array(value, dtype=float)


def _rank_supabase_chunks(document_id: str, question: str, k: int = 5):
    response = (
        supabase.table("document_chunks")
        .select("id,document_id,chunk_text,chunk_index,embedding")
        .eq("document_id", document_id)
        .execute()
    )
    chunks = response.data or []
    if not chunks:
        return []

    query_embedding = model.encode([question])[0]
    scored = []

    for chunk in chunks:
        embedding = chunk.get("embedding")
        if embedding is None:
            continue

        chunk_embedding = _parse_embedding(embedding)
        distance = np.linalg.norm(query_embedding - chunk_embedding)
        scored.append((distance, chunk))

    if not scored:
        return chunks[:k]

    scored.sort(key=lambda item: item[0])
    return [chunk for _, chunk in scored[:k]]


def retrieve_relevant_chunks(document_id: str, user_id: str, question: str, k: int = 5):
    query_embedding = model.encode([question])[0]
    query_vector = query_embedding.tolist()

    if supabase is None:
        return _local_retrieve(document_id, question, k)

    document_response = (
        supabase.table("documents")
        .select("id")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not document_response.data:
        raise HTTPException(
            status_code=404,
            detail="Document not found for this user. Please select a document that belongs to the signed-in user.",
        )

    response = supabase.rpc(
        "match_document_chunks",
        {
            "query_embedding": query_vector,
            "match_document_id": document_id,
            "match_user_id": user_id,
            "match_count": k,
        },
    ).execute()

    chunks = response.data or []
    if not chunks:
        chunks = _rank_supabase_chunks(document_id, question, k)
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="This document exists, but no chunks are saved in Supabase. Re-upload it after fixing the Supabase schema.",
            )

    return chunks


def build_context(chunks: list[dict]) -> tuple[str, list[str]]:
    context_parts = []
    sources = []

    for chunk in chunks:
        text = chunk.get("chunk_text") or chunk.get("text", "")
        source = f"chunk {chunk.get('chunk_index', 0)}"
        context_parts.append(f"\nFrom {source}:\n{text}\n")
        sources.append(source)

    return "\n".join(context_parts), sources
