from pydantic import BaseModel


class UploadResponse(BaseModel):
    document_id: str
    file_name: str
    chunks_created: int
    storage_path: str
    mode: str


class AskRequest(BaseModel):
    document_id: str
    question: str
    user_id: str


class AskResponse(BaseModel):
    answer: str
    sources: list[str]


class DocumentResponse(BaseModel):
    id: str
    file_name: str
    storage_path: str
    created_at: str | None = None