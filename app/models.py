from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TemplateType(str, Enum):
    GENERAL = "general_summary"
    WEEKLY = "weekly_report"
    MINUTES = "meeting_minutes"


class ModelConfig(BaseModel):
    provider: str = Field(default="custom")
    base_url: str
    api_key: str
    chat_model: str
    embedding_model: str


class DocumentChunk(BaseModel):
    chunk_id: str
    document_id: str
    file_name: str
    text: str
    source_label: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None


class StoredDocument(BaseModel):
    document_id: str
    file_name: str
    file_type: str
    chunk_count: int


class SourceSnippet(BaseModel):
    chunk_id: str
    file_name: str
    source_label: str
    text: str
    score: float


class IngestResponse(BaseModel):
    documents: list[StoredDocument]
    chunks_indexed: int


class ChatRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question: str
    model_settings: ModelConfig = Field(alias="model_config")
    top_k: int = 5


class ChatResponse(BaseModel):
    answer: str
    route: str
    sources: list[SourceSnippet]


class ReportRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    instruction: str = "请根据材料生成总结。"
    template: TemplateType = TemplateType.GENERAL
    model_settings: ModelConfig = Field(alias="model_config")
    top_k: int = 8


class ReportResponse(BaseModel):
    content: str
    template_used: TemplateType
    fallback_used: bool
    sources: list[SourceSnippet]


class DeleteDocumentResponse(BaseModel):
    deleted_document_id: str
    deleted_file_name: str
    remaining_documents: int
