from __future__ import annotations

import re
from pathlib import Path

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

from app.models import DocumentChunk


class DocumentParser:
    def parse(self, path: Path, document_id: str) -> list[DocumentChunk]:
        suffix = path.suffix.lower()
        if suffix == ".docx":
            return self._parse_docx(path, document_id)
        if suffix in {".xlsx", ".xlsm", ".xltx", ".xltm"}:
            return self._parse_xlsx(path, document_id)
        if suffix == ".pdf":
            return self._parse_pdf(path, document_id)
        raise ValueError(f"Unsupported file type: {path.suffix}")

    def _parse_docx(self, path: Path, document_id: str) -> list[DocumentChunk]:
        doc = DocxDocument(path)
        chunks: list[DocumentChunk] = []
        current_heading = "Document"
        paragraph_index = 0

        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ""
            if "heading" in style_name:
                current_heading = text
                continue
            paragraph_index += 1
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document_id}-p-{paragraph_index}",
                    document_id=document_id,
                    file_name=path.name,
                    text=text,
                    source_label=f"{current_heading} / paragraph {paragraph_index}",
                    metadata={"type": "paragraph", "heading": current_heading, "index": paragraph_index},
                )
            )

        table_index = 0
        for table in doc.tables:
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    rows.append(" | ".join(cells))
            if not rows:
                continue
            table_index += 1
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document_id}-t-{table_index}",
                    document_id=document_id,
                    file_name=path.name,
                    text="\n".join(rows),
                    source_label=f"table {table_index}",
                    metadata={"type": "table", "index": table_index},
                )
            )
        return self._normalize_chunks(chunks)

    def _parse_xlsx(self, path: Path, document_id: str) -> list[DocumentChunk]:
        workbook = load_workbook(path, read_only=True, data_only=True)
        chunks: list[DocumentChunk] = []
        sheet_index = 0
        for sheet in workbook.worksheets:
            sheet_index += 1
            lines: list[str] = []
            row_count = 0
            for row in sheet.iter_rows(values_only=True):
                values = [str(item).strip() for item in row if item not in (None, "")]
                if not values:
                    continue
                row_count += 1
                lines.append(" | ".join(values))
                if len(lines) == 12:
                    chunks.append(
                        DocumentChunk(
                            chunk_id=f"{document_id}-s-{sheet_index}-{len(chunks) + 1}",
                            document_id=document_id,
                            file_name=path.name,
                            text="\n".join(lines),
                            source_label=f"{sheet.title} / rows {max(1, row_count - len(lines) + 1)}-{row_count}",
                            metadata={"type": "sheet_rows", "sheet": sheet.title},
                        )
                    )
                    lines = []
            if lines:
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"{document_id}-s-{sheet_index}-{len(chunks) + 1}",
                        document_id=document_id,
                        file_name=path.name,
                        text="\n".join(lines),
                        source_label=f"{sheet.title} / trailing rows",
                        metadata={"type": "sheet_rows", "sheet": sheet.title},
                    )
                )
        return self._normalize_chunks(chunks)

    def _parse_pdf(self, path: Path, document_id: str) -> list[DocumentChunk]:
        reader = PdfReader(str(path))
        chunks: list[DocumentChunk] = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            blocks = [item.strip() for item in re.split(r"\n{2,}", text) if item.strip()]
            for block_index, block in enumerate(blocks, start=1):
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"{document_id}-pdf-{page_number}-{block_index}",
                        document_id=document_id,
                        file_name=path.name,
                        text=block,
                        source_label=f"page {page_number} / block {block_index}",
                        metadata={"type": "pdf_block", "page": page_number},
                    )
                )
        return self._normalize_chunks(chunks)

    def _normalize_chunks(self, chunks: list[DocumentChunk]) -> list[DocumentChunk]:
        normalized: list[DocumentChunk] = []
        for chunk in chunks:
            text = re.sub(r"\s+", " ", chunk.text).strip()
            if len(text) < 20:
                continue
            normalized.append(chunk.model_copy(update={"text": text}))
        return normalized
