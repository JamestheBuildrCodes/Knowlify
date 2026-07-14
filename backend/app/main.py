"""
Cognivault backend entrypoint.

MVP scope (Phase 1 of the roadmap): a user submits a video link or file,
we transcribe it, run it through the structured-knowledge pipeline, and
let them export a document or chat with that single video's transcript.

Everything here is intentionally the narrow MVP slice, not the full
Knowledge OS -- see /app/pipeline for where Phase 2/3 features
(embeddings, cross-library search, knowledge graph) will plug in later.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import ingest, jobs, export, chat
from app.db import init_db

app = FastAPI(
    title="Knowlify API",
    description="AI Knowledge Intelligence Platform - MVP (video-first wedge)",
    version="0.1.0",
)

# In production, lock this down to the actual frontend origin(s).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router, prefix="/api/ingest", tags=["ingest"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(export.router, prefix="/api/export", tags=["export"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])


@app.on_event("startup")
def on_startup():
    # Dev convenience only -- swap for Alembic migrations before staging.
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}
