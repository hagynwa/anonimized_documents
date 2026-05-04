"""
PDF redaction using PyMuPDF.
Uses true redaction annotations — underlying text data is removed, not just visually covered.
"""
import io
from pathlib import Path

import fitz  # PyMuPDF

from processors.pii_detector import PiiEntity


def redact_pdf(data: bytes, entities: list[PiiEntity]) -> bytes:
    """Apply true redactions to PDF and return redacted bytes."""
    doc = fitz.open(stream=data, filetype="pdf")

    for page in doc:
        for entity in entities:
            _redact_text_on_page(page, entity.text)

        # Apply all pending redactions on this page (removes text data)
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

    output = io.BytesIO()
    doc.save(output, garbage=4, deflate=True, clean=True)
    doc.close()
    return output.getvalue()


def extract_text(data: bytes) -> str:
    """Extract all text from PDF for PII detection."""
    doc = fitz.open(stream=data, filetype="pdf")
    pages: list[str] = []
    for page in doc:
        pages.append(page.get_text("text"))
    doc.close()
    return "\n\n".join(pages)


def _redact_text_on_page(page: fitz.Page, text: str) -> None:
    """Find all occurrences of `text` on the page and add redaction annotations."""
    if not text or not text.strip():
        return

    # search_for handles RTL (Hebrew) text correctly
    rects = page.search_for(text, quads=False)
    for rect in rects:
        # Expand rect slightly to cover ascenders/descenders
        expanded = fitz.Rect(
            rect.x0 - 1, rect.y0 - 1, rect.x1 + 1, rect.y1 + 1
        )
        page.add_redact_annot(expanded, fill=(0, 0, 0))  # black fill

    # Also try case-insensitive for names
    if text != text.lower():
        rects_lower = page.search_for(text.lower(), quads=False)
        rects_upper = page.search_for(text.upper(), quads=False)
        for rect in rects_lower + rects_upper:
            expanded = fitz.Rect(
                rect.x0 - 1, rect.y0 - 1, rect.x1 + 1, rect.y1 + 1
            )
            page.add_redact_annot(expanded, fill=(0, 0, 0))
