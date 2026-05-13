import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

from .database import supabase

LOCAL_DOCUMENTS: dict[str, dict] = {}


def _serialize_embedding(embedding):
    if hasattr(embedding, "tolist"):
        return embedding.tolist()
    return list(embedding)


def create_document_record(document_id: str, user_id: str, file_name: str, storage_path: str):
    if supabase is None:
        LOCAL_DOCUMENTS[document_id] = {
            "id": document_id,
            "user_id": user_id,
            "file_name": file_name,
            "storage_path": storage_path,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "chunks": [],
        }
        return LOCAL_DOCUMENTS[document_id]

    payload = {
        "id": document_id,
        "user_id": user_id,
        "file_name": file_name,
        "storage_path": storage_path,
    }
    return supabase.table("documents").insert(payload).execute().data[0]


def save_document_chunks(document_id: str, chunks: list[dict], embeddings):
    records = []

    for chunk, embedding in zip(chunks, embeddings):
        records.append({
            "id": str(uuid.uuid4()),
            "document_id": document_id,
            "chunk_text": chunk["text"],
            "chunk_index": chunk.get("chunk_index", 0),
            "embedding": _serialize_embedding(embedding),
        })

    if supabase is None:
        LOCAL_DOCUMENTS.setdefault(document_id, {"chunks": []})
        LOCAL_DOCUMENTS[document_id]["chunks"] = records
        return records

    if records:
        try:
            supabase.table("document_chunks").insert(records).execute()
        except Exception as error:
            _delete_document_record(document_id)
            raise HTTPException(
                status_code=500,
                detail=(
                    "The document was chunked, but the chunks were not saved to Supabase. "
                    "Check that the document_chunks table, pgvector extension, and embedding vector(384) column exist."
                ),
            ) from error

        count_response = (
            supabase.table("document_chunks")
            .select("id", count="exact")
            .eq("document_id", document_id)
            .execute()
        )
        if count_response.count != len(records):
            _delete_document_record(document_id)
            raise HTTPException(
                status_code=500,
                detail="Supabase did not confirm that all document chunks were saved.",
            )

    return records


def _delete_document_record(document_id: str):
    if supabase is None:
        LOCAL_DOCUMENTS.pop(document_id, None)
        return

    try:
        supabase.table("documents").delete().eq("id", document_id).execute()
    except Exception:
        pass


def list_user_documents(user_id: str):
    if supabase is None:
        return [
            {
                "id": doc["id"],
                "file_name": doc["file_name"],
                "storage_path": doc["storage_path"],
                "created_at": doc["created_at"],
            }
            for doc in LOCAL_DOCUMENTS.values()
            if doc["user_id"] == user_id
        ]

    return (
        supabase.table("documents")
        .select("id,file_name,storage_path,created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


def delete_document(document_id: str, user_id: str):
    if supabase is None:
        doc = LOCAL_DOCUMENTS.get(document_id)
        if doc and doc["user_id"] == user_id:
            del LOCAL_DOCUMENTS[document_id]
            return True
        return False

    result = (
        supabase.table("documents")
        .delete()
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(result.data)
