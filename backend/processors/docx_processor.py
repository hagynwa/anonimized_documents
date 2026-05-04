"""
DOCX redaction using python-docx.
Replaces PII text with black-on-black blocks (██████) that visually redact the content.
For .doc files, LibreOffice is used to convert to .docx first.
"""
import io
import os
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from processors.pii_detector import PiiEntity


def redact_docx(data: bytes, entities: list[PiiEntity]) -> bytes:
    """Redact PII from a .docx file and return redacted bytes."""
    doc = Document(io.BytesIO(data))
    texts = [e.text for e in entities if e.text]

    for paragraph in doc.paragraphs:
        _redact_paragraph(paragraph, texts)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    _redact_paragraph(paragraph, texts)

    output = io.BytesIO()
    doc.save(output)
    return output.getvalue()


def convert_doc_to_docx(data: bytes) -> bytes:
    """Convert .doc to .docx using LibreOffice. Raises RuntimeError if unavailable."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = os.path.join(tmpdir, "input.doc")
        with open(input_path, "wb") as f:
            f.write(data)

        result = subprocess.run(
            [
                "libreoffice",
                "--headless",
                "--convert-to", "docx",
                "--outdir", tmpdir,
                input_path,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise RuntimeError(f"LibreOffice conversion failed: {result.stderr}")

        output_path = os.path.join(tmpdir, "input.docx")
        if not os.path.exists(output_path):
            raise RuntimeError("LibreOffice did not produce output file")

        with open(output_path, "rb") as f:
            return f.read()


def extract_text(data: bytes) -> str:
    """Extract all text from .docx for PII detection."""
    doc = Document(io.BytesIO(data))
    parts: list[str] = []
    for paragraph in doc.paragraphs:
        parts.append(paragraph.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    parts.append(paragraph.text)
    return "\n".join(parts)


def _redact_paragraph(paragraph, pii_texts: list[str]) -> None:
    full_text = paragraph.text
    if not full_text.strip():
        return

    for pii in pii_texts:
        if pii not in full_text:
            continue
        # Rebuild runs so the PII span sits in its own run, then redact that run
        _split_and_redact_runs(paragraph, pii)
        full_text = paragraph.text  # refresh after modification


def _split_and_redact_runs(paragraph, pii: str) -> None:
    """Find `pii` across runs and replace with redacted run."""
    full_text = "".join(r.text for r in paragraph.runs)
    if pii not in full_text:
        return

    # Build new run texts with redaction markers
    redacted_marker = "\x00REDACTED\x00"
    new_full = full_text.replace(pii, redacted_marker)

    # Distribute new text back across runs proportionally
    # Simplest reliable approach: flatten to one run per segment
    if not paragraph.runs:
        return

    # Copy style from first run
    ref_run = paragraph.runs[0]

    # Clear all existing runs
    for run in paragraph.runs:
        run.text = ""

    # Re-create content in the first run, splitting on marker
    segments = new_full.split(redacted_marker)
    occurrences = full_text.count(pii)

    # Use first run's XML parent (paragraph._p) to insert new runs
    p = paragraph._p
    # Remove existing run elements
    for r_elem in p.findall(qn("w:r")):
        p.remove(r_elem)

    seg_iter = iter(segments)
    for i, seg in enumerate(seg_iter):
        if seg:
            run = paragraph.add_run(seg)
            _copy_run_format(run, ref_run)
        if i < occurrences:
            redact_run = paragraph.add_run("█" * max(len(pii), 5))
            _apply_redaction_style(redact_run, ref_run)


def _copy_run_format(target, source) -> None:
    if source.bold is not None:
        target.bold = source.bold
    if source.italic is not None:
        target.italic = source.italic
    if source.font.size:
        target.font.size = source.font.size


def _apply_redaction_style(run, ref_run) -> None:
    _copy_run_format(run, ref_run)
    run.font.color.rgb = RGBColor(0, 0, 0)
    # Set character shading to black via XML
    rPr = run._r.get_or_add_rPr()
    shd = rPr.get_or_add_shd()
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "000000")
