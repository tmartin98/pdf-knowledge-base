import logging
from dataclasses import asdict
from pathlib import Path

import anthropic
import gradio as gr
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.ingest import IngestError, read_pdf
from app.rag import LLM, Answer, ask, claude
from app.store import Store
from app.ui import build_ui

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

DATA_DIR = Path("data")
MAX_PDF_BYTES = 50 * 1024 * 1024


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def create_app(store: Store | None = None, llm: LLM = claude) -> FastAPI:
    store = store or Store(DATA_DIR / "chroma")

    def ingest(files: list[tuple[str, bytes]]) -> list[dict]:
        results = []
        for name, data in files:
            if len(data) > MAX_PDF_BYTES:
                results.append({"document": name, "status": "error", "error": "file is larger than 50 MB"})
                continue
            try:
                chunks = read_pdf(data, name)
            except IngestError as e:
                results.append({"document": name, "status": "error", "error": str(e)})
                continue
            added = store.add(chunks)
            results.append(
                {"document": name, "status": "added" if added else "duplicate", "chunks": len(chunks)}
            )
        return results

    def answer(question: str) -> Answer:
        return ask(question, store, llm)

    api = FastAPI(title="PDF knowledge base")

    @api.exception_handler(httpx.HTTPError)
    def ollama_down(request: Request, exc: httpx.HTTPError):
        return JSONResponse({"detail": f"Embedding service (Ollama) failed: {exc}"}, status_code=503)

    @api.exception_handler(anthropic.APIError)
    @api.exception_handler(RuntimeError)
    def llm_failed(request: Request, exc: Exception):
        return JSONResponse({"detail": f"Language model call failed: {exc}"}, status_code=502)

    @api.post("/api/documents")
    async def upload(files: list[UploadFile]) -> list[dict]:
        return ingest([(f.filename or "document.pdf", await f.read()) for f in files])

    @api.get("/api/documents")
    def documents() -> list[dict]:
        return store.documents()

    @api.post("/api/chat")
    def chat(req: ChatRequest) -> dict:
        return asdict(answer(req.question))

    return gr.mount_gradio_app(api, build_ui(ingest, answer, store.documents, store.texts), path="/")
