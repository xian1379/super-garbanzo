from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.models import (
    ChatRequest,
    ChatResponse,
    DeleteDocumentResponse,
    IngestResponse,
    ReportRequest,
    ReportResponse,
    StoredDocument,
)
from app.services.document_parser import DocumentParser
from app.services.model_client import LLMGateway
from app.services.retriever import Retriever
from app.services.storage import LocalStore
from app.services.workflow import AgentWorkflow


class DocumentAgentService:
    def __init__(self, data_root: Path) -> None:
        self.store = LocalStore(data_root)
        self.parser = DocumentParser()
        self.llm_gateway = LLMGateway()
        self.retriever = Retriever(self.llm_gateway)
        self.workflow = AgentWorkflow(self.llm_gateway, self.retriever)

    def ingest(self, files: list[UploadFile], model_config) -> IngestResponse:
        documents = self.store.list_documents()
        chunks = self.store.list_chunks()
        new_documents: list[StoredDocument] = []
        new_chunks = []

        for upload in files:
            data = upload.file.read()
            saved_path = self.store.save_upload(upload.filename, data)
            document_id = uuid4().hex
            parsed_chunks = self.parser.parse(saved_path, document_id)
            indexed_chunks = self.retriever.index_chunks(parsed_chunks, model_config)
            chunks.extend(indexed_chunks)
            record = StoredDocument(
                document_id=document_id,
                file_name=upload.filename,
                file_type=saved_path.suffix.lower(),
                chunk_count=len(indexed_chunks),
            )
            documents.append(record)
            new_documents.append(record)
            new_chunks.extend(indexed_chunks)

        self.store.persist(documents, chunks)
        return IngestResponse(documents=new_documents, chunks_indexed=len(new_chunks))

    def chat(self, request: ChatRequest) -> ChatResponse:
        chunks = self.store.list_chunks()
        return self.workflow.answer_question(
            question=request.question,
            chunks=chunks,
            model_config=request.model_settings,
            top_k=request.top_k,
        )

    def generate_report(self, request: ReportRequest) -> ReportResponse:
        chunks = self.store.list_chunks()
        return self.workflow.generate_report(
            instruction=request.instruction,
            template=request.template,
            chunks=chunks,
            model_config=request.model_settings,
            top_k=request.top_k,
        )

    def list_documents(self) -> list[StoredDocument]:
        return self.store.list_documents()

    def delete_document(self, document_id: str) -> DeleteDocumentResponse:
        deleted = self.store.delete_document(document_id)
        remaining = len(self.store.list_documents())
        return DeleteDocumentResponse(
            deleted_document_id=deleted.document_id,
            deleted_file_name=deleted.file_name,
            remaining_documents=remaining,
        )
