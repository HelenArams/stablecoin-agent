"""Turn an invoice file into plain text for the model. Text and simple text-layer PDFs."""

from __future__ import annotations

from pathlib import Path

MAX_CHARS = 20_000  # an invoice longer than this is not an invoice


class UnsupportedDocument(ValueError):
    pass


def read_invoice(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text = _pdf_text(path)
    elif suffix in ("", ".txt", ".md", ".eml"):
        text = path.read_text(errors="replace")
    else:
        raise UnsupportedDocument(f"don't know how to read {suffix} files")
    text = text.strip()
    if not text:
        raise UnsupportedDocument(f"{path.name}: no text found (scanned PDF?)")
    if len(text) > MAX_CHARS:
        raise UnsupportedDocument(f"{path.name}: {len(text)} chars, refusing")
    return text


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise UnsupportedDocument("PDF support needs the 'pdf' extra (pypdf)") from None
    reader = PdfReader(path)
    if len(reader.pages) > 5:
        raise UnsupportedDocument(f"{path.name}: {len(reader.pages)} pages, refusing")
    return "\n".join(page.extract_text() or "" for page in reader.pages)
