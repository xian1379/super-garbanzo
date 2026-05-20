from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from app.models import ChatRequest, ModelConfig, ReportRequest, TemplateType
from app.services.orchestrator import DocumentAgentService


APP_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = APP_ROOT / "data"

app = FastAPI(title="Document Agent Demo")
service = DocumentAgentService(DATA_ROOT)


def parse_model_config(
    provider: str,
    base_url: str,
    api_key: str,
    chat_model: str,
    embedding_model: str,
) -> ModelConfig:
    return ModelConfig(
        provider=provider,
        base_url=base_url,
        api_key=api_key,
        chat_model=chat_model,
        embedding_model=embedding_model,
    )


@app.get("/documents")
def list_documents():
    return service.list_documents()


@app.delete("/documents/{document_id}")
def delete_document(document_id: str):
    try:
        return service.delete_document(document_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/ingest")
def ingest(
    files: list[UploadFile] = File(...),
    provider: str = Form(...),
    base_url: str = Form(...),
    api_key: str = Form(...),
    chat_model: str = Form(...),
    embedding_model: str = Form(...),
):
    try:
        config = parse_model_config(provider, base_url, api_key, chat_model, embedding_model)
        return service.ingest(files, config)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc).replace("sk-", "sk-***")) from exc


@app.post("/chat")
def chat(request: ChatRequest):
    try:
        return service.chat(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc).replace("sk-", "sk-***")) from exc


@app.post("/generate-report")
def generate_report(request: ReportRequest):
    try:
        return service.generate_report(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc).replace("sk-", "sk-***")) from exc


@app.get("/health")
def health():
    return {"status": "ok", "templates": [item.value for item in TemplateType]}
