from __future__ import annotations

import os
from dataclasses import dataclass

from docx import Document
from pdfminer.high_level import extract_text as pdf_extract_text


# Business logic layer

@dataclass(frozen=True)
class ParseResult:
    text: str
    source: str  # "pdf" | "docx" | "text"
    warnings: list[str]


def parse_resume_file(file_path: str, mime_type: str | None = None) -> ParseResult:
    ext = os.path.splitext(file_path.lower())[1]
    warnings: list[str] = []

    if ext == ".pdf" or (mime_type == "application/pdf"):
        text = (pdf_extract_text(file_path) or "").strip()
        if not text:
            warnings.append("pdf_parsed_empty_text")
        return ParseResult(text=text, source="pdf", warnings=warnings)

    if ext == ".docx" or (mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"):
        doc = Document(file_path)
        text = "\n".join(p.text for p in doc.paragraphs).strip()
        if not text:
            warnings.append("docx_parsed_empty_text")
        return ParseResult(text=text, source="docx", warnings=warnings)

    # MVP fallback: treat as plain text if it is a .txt or unknown (you can tighten this later)
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read().strip()
        return ParseResult(text=text, source="text", warnings=["fallback_text_mode"])
    except Exception:
        return ParseResult(text="", source="text", warnings=["unrecognized_file_type"])
