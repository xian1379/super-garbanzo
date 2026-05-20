from __future__ import annotations

import json
from pathlib import Path

from app.models import DocumentChunk, StoredDocument


class LocalStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.upload_dir = self.root / "uploads"
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.documents_path = self.root / "documents.json"
        self.chunks_path = self.root / "chunks.json"

    def save_upload(self, file_name: str, data: bytes) -> Path:
        target = self.upload_dir / file_name
        target.write_bytes(data)
        return target

    def list_documents(self) -> list[StoredDocument]:
        if not self.documents_path.exists():
            return []
        payload = json.loads(self.documents_path.read_text(encoding="utf-8"))
        return [StoredDocument.model_validate(item) for item in payload]

    def list_chunks(self) -> list[DocumentChunk]:
        if not self.chunks_path.exists():
            return []
        payload = json.loads(self.chunks_path.read_text(encoding="utf-8"))
        return [DocumentChunk.model_validate(item) for item in payload]

    def persist(self, documents: list[StoredDocument], chunks: list[DocumentChunk]) -> None:
        self.documents_path.write_text(
            json.dumps([item.model_dump() for item in documents], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.chunks_path.write_text(
            json.dumps([item.model_dump() for item in chunks], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def delete_document(self, document_id: str) -> StoredDocument:
        documents = self.list_documents()
        chunks = self.list_chunks()

        target = next((doc for doc in documents if doc.document_id == document_id), None)
        if target is None:
            raise ValueError("Document not found.")

        remaining_documents = [doc for doc in documents if doc.document_id != document_id]
        remaining_chunks = [chunk for chunk in chunks if chunk.document_id != document_id]
        self.persist(remaining_documents, remaining_chunks)

        if not any(doc.file_name == target.file_name for doc in remaining_documents):
            upload_path = self.upload_dir / target.file_name
            if upload_path.exists():
                upload_path.unlink()

        return target
