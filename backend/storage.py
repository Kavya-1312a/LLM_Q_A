from pathlib import Path
import mimetypes

from fastapi import UploadFile

from .config import SUPABASE_BUCKET, UPLOAD_DIR
from .database import supabase


async def save_upload(file: UploadFile, document_id: str, user_id: str) -> tuple[Path, str, str]:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    extension = Path(file.filename or "").suffix.lower() or ".bin"
    local_path = UPLOAD_DIR / f"{document_id}{extension}"
    contents = await file.read()
    local_path.write_bytes(contents)

    storage_path = f"users/{user_id}/documents/{document_id}{extension}"

    if supabase is None:
        return local_path, str(local_path), "local"

    content_type = file.content_type or "application/octet-stream"
    if content_type == "application/octet-stream":
        guessed_type, _ = mimetypes.guess_type(file.filename or "")
        if guessed_type:
            content_type = guessed_type

    try:
        supabase.storage.from_(SUPABASE_BUCKET).upload(
            path=storage_path,
            file=contents,
            file_options={"content-type": content_type, "upsert": "true"},
        )
        return local_path, storage_path, "supabase"
    except Exception:
        # Fall back to local mode if cloud upload fails (e.g. MIME/size policies).
        return local_path, str(local_path), "local"
