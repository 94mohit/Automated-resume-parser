"""Document text extraction for PDF (via PDFPlumber), DOCX (via python-docx), and TXT."""

from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path

import pdfplumber
from docx import Document


def compute_file_hash(data: bytes) -> str:
    """Return SHA-256 hex digest of raw resume bytes."""
    return hashlib.sha256(data).hexdigest()


def _normalize_extracted_text(raw: str) -> str:
    """Normalize ligatures, bullet symbols, and excessive whitespace while preserving lines."""
    replacements = {
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\u00a0": " ",
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "- ",
        "\uf0b7": "- ",
        "\u25cf": "- ",
    }
    for old, new in replacements.items():
        raw = raw.replace(old, new)

    lines: list[str] = []
    for line in raw.splitlines():
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
        elif lines and lines[-1] != "":
            lines.append("")
    return "\n".join(lines).strip()


def extract_text_from_pdf_bytes(data: bytes) -> str:
    """Extract text from PDF bytes using pdfplumber."""
    pages_text: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            text = page.extract_text(x_tolerance=2, y_tolerance=3) or ""
            if not text.strip():
                # Fallback to word-level extraction if standard layout yields empty output
                words = page.extract_words() or []
                text = " ".join(w.get("text", "") for w in words)
            if text.strip():
                pages_text.append(text)
    return _normalize_extracted_text("\n\n".join(pages_text))


def extract_text_from_docx_bytes(data: bytes) -> str:
    """Extract text from DOCX paragraphs and tables using python-docx."""
    doc = Document(io.BytesIO(data))
    blocks: list[str] = []

    for para in doc.paragraphs:
        txt = para.text.strip()
        if txt:
            blocks.append(txt)

    # Many modern DOCX resume templates place headers or sidebars in tables
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                # Deduplicate merged cells that repeat identical text
                deduped = list(dict.fromkeys(row_cells))
                blocks.append(" | ".join(deduped))

    return _normalize_extracted_text("\n".join(blocks))


def extract_text_from_bytes(data: bytes, filename: str) -> tuple[str, str]:
    """Extract normalized text and file extension from uploaded resume bytes."""
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext == "pdf":
        return extract_text_from_pdf_bytes(data), "pdf"
    if ext == "docx":
        return extract_text_from_docx_bytes(data), "docx"
    if ext == "txt":
        return _normalize_extracted_text(data.decode("utf-8", errors="replace")), "txt"
    raise ValueError(f"Unsupported file format '.{ext}'. Supported formats: PDF, DOCX, TXT.")


def extract_text_from_file(filepath: str | Path) -> tuple[str, str]:
    """Extract normalized text from a file path on disk."""
    path = Path(filepath)
    return extract_text_from_bytes(path.read_bytes(), path.name)
