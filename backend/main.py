import uuid
import logging
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .schemas import UploadResponse, AskRequest, AskResponse, DocumentResponse
from .storage import save_upload
from .documents import create_document_record, save_document_chunks, list_user_documents, delete_document, LOCAL_DOCUMENTS
from .retrieval import retrieve_relevant_chunks, build_context
from llm.groq_client import ask_groq
from processing.chunking import chunk_documents
from embeddings.embedder import model
from loader.file_loader import load_file

app = FastAPI(title="LLM Q&A Backend", version="1.0.0")

# Configure simple logging to stdout for debugging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check endpoint
@app.get("/health")
async def health():
    return {"status": "ok"}


# Upload file endpoint
@app.post("/upload-file", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...), user_id: str = Form(...)):
    try:
        # Generate document ID
        document_id = str(uuid.uuid4())
        
        # Save file to storage
        local_path, storage_path, mode = await save_upload(file, document_id, user_id)
        
        # Load and process file
        documents = load_file(str(local_path), file.filename)
        logger.info("Loaded %d document parts from %s", len(documents), file.filename)
        if documents:
            # log a preview of the first part for debugging
            try:
                preview = documents[0].get("text", "")[:200]
                logger.info("First document preview: %s", preview)
            except Exception:
                logger.exception("Failed to preview loaded document text")

        # Chunk documents
        chunks = chunk_documents(documents, chunk_size=800, overlap=120)
        logger.info("Created %d chunks for document %s", len(chunks), document_id)
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="No readable text was extracted from this file, so it could not be indexed.",
            )
        
        # Create embeddings
        texts = [chunk["text"] for chunk in chunks]
        embeddings = model.encode(texts)
        
        # Save document record
        create_document_record(document_id, user_id, file.filename or "unknown", storage_path)
        
        # Save chunks with embeddings
        save_document_chunks(document_id, chunks, embeddings)
        
        return UploadResponse(
            document_id=document_id,
            file_name=file.filename or "unknown",
            chunks_created=len(chunks),
            storage_path=storage_path,
            mode=mode,
        )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


# Ask question endpoint
@app.post("/ask", response_model=AskResponse)
async def ask_question(
    question: str = Form(...),
    document_id: str = Form(...),
    user_id: str = Form(...)
):
    try:
        if not question or not document_id:
            raise HTTPException(status_code=400, detail="Missing question or document_id")
        
        # Retrieve relevant chunks
        chunks = retrieve_relevant_chunks(document_id, user_id, question, k=5)

        # If no chunks found, return a helpful error
        if not chunks:
            raise HTTPException(status_code=400, detail="No indexed content found for the given document_id. Ensure you selected the correct document and that it was indexed successfully.")

        # Build context from chunks
        context, sources = build_context(chunks)

        if not context.strip():
            raise HTTPException(status_code=400, detail="Document context is empty after retrieval. The document may not have been indexed correctly.")

        # Log context preview and question for debugging
        try:
            logger.info("Ask context preview: %s", (context or "")[:1000])
            logger.info("Ask question: %s", question)
        except Exception:
            logger.exception("Failed to log context/question")

        # Get answer from Groq
        answer = ask_groq(context, question)

        try:
            logger.info("Groq answer preview: %s", (answer or "")[:1000])
        except Exception:
            logger.exception("Failed to log Groq answer preview")

        return AskResponse(
            answer=answer,
            sources=sources,
        )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


# List documents endpoint
@app.get("/documents")
async def get_documents(user_id: str = ""):
    try:
        documents = list_user_documents(user_id)
        return {"documents": documents}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


# Delete document endpoint
@app.delete("/documents/{document_id}")
async def delete_doc(document_id: str, user_id: str = ""):
    try:
        success = delete_document(document_id, user_id)
        if not success:
            raise HTTPException(status_code=404, detail="Document not found")
        return {"message": "Document deleted successfully"}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/debug/document/{document_id}")
async def debug_document(document_id: str):
    try:
        doc = LOCAL_DOCUMENTS.get(document_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found in local storage")
        return doc
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/debug/context")
async def debug_context(document_id: str, user_id: str, question: str = ""):
    try:
        chunks = retrieve_relevant_chunks(document_id, user_id, question, k=5)
        context, sources = build_context(chunks)
        return {"chunks": chunks, "context": context, "sources": sources}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/ask-debug")
async def ask_debug(
    question: str = Form(...),
    document_id: str = Form(...),
    user_id: str = Form(...),
):
    """Debug version of /ask that returns chunks, built context and raw model answer."""
    try:
        if not question or not document_id:
            raise HTTPException(status_code=400, detail="Missing question or document_id")

        chunks = retrieve_relevant_chunks(document_id, user_id, question, k=5)

        if not chunks:
            raise HTTPException(status_code=400, detail="No indexed content found for the given document_id.")

        context, sources = build_context(chunks)

        if not context.strip():
            raise HTTPException(status_code=400, detail="Document context is empty after retrieval.")

        logger.info("[ask-debug] context preview: %s", (context or "")[:1000])

        answer = ask_groq(context, question)

        return {"chunks": chunks, "context": context, "answer": answer, "sources": sources}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=str(e))
