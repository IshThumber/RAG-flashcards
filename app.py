import os
import uuid
import json
from typing import List, Dict

from fastapi import FastAPI, UploadFile, File, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from steps.s3_upload import s3_put
from steps.pdf_text import extract_pdf_text
from steps.chunk import chunk_text
from steps.embed import bedrock_embed
from steps.opensearch_index import ensure_index, index_chunks, search_knn, get_index_status, reset_index
from steps.claude_flashcards import generate_flashcards_from_context
from steps.claude_chat import chat_claude
from steps.rag_chat import rag_chat_once

load_dotenv()

app = FastAPI(title="RAG Flashcard Generator", version="2.0.0")
print("[app] module loaded: FastAPI app created")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    print(f"[app] static mounted at /static (dir={static_dir})")
else:
    print(f"[app] static dir not found: {static_dir}")


@app.get("/", response_class=FileResponse)
async def root_index():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "RAG Flashcard Generator API"}


class GenerateRequest(BaseModel):
    topic: str
    count: int = 5


class ChatRequest(BaseModel):
    message: str


@app.on_event("startup")
async def startup():
    try:
        await ensure_index()
        print("[startup] ensure_index: OK")
    except Exception as e:
        print(f"[startup] ensure_index failed: {e}")
        # Continue anyway - will fail on first upload if not fixed


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files supported")

    # Ingest pipeline: Upload → extract → chunk → embed → index
    doc_id = str(uuid.uuid4())
    key = f"documents/{doc_id}.pdf"

    content = await file.read()
    await s3_put(key, content)

    text = await extract_pdf_text(content)
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extractable text found in PDF. Enable Textract for scanned PDFs.")

    chunks = await chunk_text(text)
    embeddings = [await bedrock_embed(c) for c in chunks]
    try:
        await index_chunks(doc_id, chunks, embeddings)
    except Exception as e:
        msg = str(e)
        if 'AuthorizationException' in msg or 'security_exception' in msg or '403' in msg:
            raise HTTPException(status_code=403, detail="OpenSearch authorization failed. Map your IAM user/role to an OpenSearch role with write permissions (e.g., all_access) or adjust the domain access policy.")
        raise
    return {"doc_id": doc_id}


@app.post("/generate")
async def generate(req: GenerateRequest) -> List[Dict[str, str]]:
    # Retrieve context from OpenSearch, then have Claude produce flashcards
    query_vec = await bedrock_embed(req.topic)
    hits = await search_knn(query_vec, size=max(5, req.count))
    context = "\n\n".join(h["text"] for h in hits)
    flashcards = await generate_flashcards_from_context(context, req.topic, req.count)
    return flashcards


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/chat")
async def chat(req: ChatRequest):
    # RAG-grounded single turn: retrieve from vector index, then answer from context
    result = await rag_chat_once(req.message)
    return {"reply": result.get("answer"), "grounded": result.get("grounded"), "citations": result.get("citations", [])}


@app.get("/config")
async def config():
    os_status = await get_index_status()
    return {
        "aws_region": os.getenv("AWS_REGION"),
        "s3_bucket": os.getenv("S3_BUCKET"),
        "opensearch_endpoint": os.getenv("OPENSEARCH_ENDPOINT"),
        "opensearch_index": os.getenv("OPENSEARCH_INDEX", "flashcards"),
        "embed_model": os.getenv("BEDROCK_EMBED_MODEL", "amazon.titan-embed-text-v1"),
        "claude_model": os.getenv("BEDROCK_CLAUDE_MODEL", "anthropic.claude-3-haiku-20240307-v1:0"),
        "opensearch": os_status,
    }


@app.post("/reset-index")
async def reset_index_endpoint():
    """Reset OpenSearch index with proper knn_vector mapping"""
    try:
        await reset_index()
        return {"ok": True, "message": "Index reset and recreated with proper mapping"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
