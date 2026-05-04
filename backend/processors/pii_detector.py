import json
import re
from dataclasses import dataclass

import google.generativeai as genai
from config import settings

genai.configure(api_key=settings.google_api_key)

MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = """You are a PII (Personally Identifiable Information) detection system for documents in Hebrew and English.

Your task: analyze the provided text and identify ALL PII entities.

Return a JSON array only — no explanation, no markdown, no extra text.
Each item must have:
  "text"  — the EXACT string as it appears in the document (preserve original formatting, spacing, punctuation)
  "type"  — one of: NAME, ID_NUMBER, PHONE, EMAIL, ADDRESS, BANK_ACCOUNT, CREDIT_CARD, DATE_OF_BIRTH, PASSPORT, LICENSE_PLATE, ORGANIZATION, OTHER_PII

Hebrew PII to detect:
- שם פרטי + שם משפחה (first and last names)
- מספר תעודת זהות — 9-digit Israeli ID (e.g. 123456789, or with dashes/dots)
- מספרי טלפון — 05X-XXXXXXX, 05XXXXXXXX, 0X-XXXXXXX, +972-XX-XXXXXXX
- כתובות מגורים — רחוב X מספר Y, עיר, מיקוד
- מספרי חשבון בנק, מספרי ניתוב
- תאריכי לידה (DD/MM/YYYY or textual Hebrew dates)
- מספרי דרכון

English PII to detect:
- Full names (first + last, or name with title)
- SSN, national ID numbers
- Phone numbers in any format
- Email addresses
- Physical addresses
- Credit/debit card numbers (with or without dashes/spaces)
- Bank account and routing numbers
- Dates of birth
- Passport numbers
- Driver's license numbers

Rules:
- Include EVERY occurrence of each PII entity, even if repeated
- For names that appear multiple times, include each occurrence separately
- If a number could be an ID or phone, classify as the more likely type given context
- Return [] if no PII is found"""

_model = genai.GenerativeModel(MODEL, system_instruction=SYSTEM_PROMPT)


@dataclass
class PiiEntity:
    text: str
    type: str


def detect_pii(text: str) -> list[PiiEntity]:
    """Detect PII in text using Gemini 2.5 Flash."""
    if not text or not text.strip():
        return []

    chunks = _chunk_text(text, max_chars=30000)  # Gemini has 1M context window
    all_entities: list[PiiEntity] = []

    for chunk in chunks:
        entities = _detect_chunk(chunk)
        all_entities.extend(entities)

    # Deduplicate by exact text+type
    seen: set[tuple[str, str]] = set()
    unique: list[PiiEntity] = []
    for e in all_entities:
        key = (e.text, e.type)
        if key not in seen:
            seen.add(key)
            unique.append(e)

    return unique


def _detect_chunk(text: str) -> list[PiiEntity]:
    response = _model.generate_content(
        f"Detect all PII in the following text:\n\n{text}",
        generation_config=genai.types.GenerationConfig(
            response_mime_type="application/json",
            temperature=0,
        ),
    )

    raw = response.text.strip()

    # Strip markdown fences if model wraps in ```json
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        items = json.loads(raw)
        return [
            PiiEntity(text=item["text"], type=item.get("type", "OTHER_PII"))
            for item in items
            if isinstance(item, dict) and "text" in item and item["text"]
        ]
    except (json.JSONDecodeError, KeyError):
        return []


def _chunk_text(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + max_chars
        if end < len(text):
            # Break at paragraph boundary if possible
            boundary = text.rfind("\n\n", start, end)
            if boundary == -1:
                boundary = text.rfind("\n", start, end)
            if boundary != -1:
                end = boundary
        chunks.append(text[start:end])
        start = end

    return chunks
