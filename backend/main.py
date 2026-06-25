"""
WelNavi Busan — FastAPI Backend
Railway 배포: POST /api/chat (SSE streaming), GET /api/health, POST /api/ingest
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent import run_agent_stream

app = FastAPI(title="WelNavi Busan API", version="2.1.0")

ALLOWED = os.getenv("ALLOWED_ORIGINS", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    university_filter: str | None = None
    use_web_search: bool = True


@app.get("/api/health")
def health():
    import chromadb
    CHROMA_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", str(Path(__file__).parent / "chroma_db")))
    try:
        client    = chromadb.PersistentClient(path=str(CHROMA_DIR))
        col       = client.get_collection("welnavi_busan")
        doc_count = col.count()
    except Exception:
        doc_count = 0
    return {"status": "ok", "vector_docs": doc_count}


@app.post("/api/chat")
def chat(req: ChatRequest):
    return StreamingResponse(
        run_agent_stream(req.message, req.university_filter, req.use_web_search),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.post("/api/ingest")
def ingest():
    """벡터 DB 재구축 — Railway Shell 또는 관리자용"""
    from ingest.index import build_index
    build_index()
    return {"status": "ok", "message": "벡터 DB 재구축 완료"}
