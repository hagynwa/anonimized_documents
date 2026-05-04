# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**DocAnon** — web application for anonymizing Hebrew and English documents (PDF, DOCX, DOC).
PII is detected via Gemini 2.5 Flash and redacted with black boxes. True PDF redaction (data removed, not just covered) via PyMuPDF. DOCX redaction via python-docx.

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.11 + FastAPI |
| PII detection | Google Gemini 2.5 Flash (`gemini-2.5-flash`) via `google-generativeai` |
| PDF redaction | PyMuPDF (fitz) — `add_redact_annot` + `apply_redactions` |
| DOCX/DOC | python-docx; LibreOffice for .doc → .docx conversion |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS |
| Auth | Supabase Auth (email/password, JWT) |
| Database | Supabase PostgreSQL — `jobs` table, RLS enforced |
| Storage | Supabase Storage — `uploads/` and `processed/` private buckets |
| Deployment | Railway (backend + frontend), GitHub for CI/CD |

## Dev commands

### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # fill in secrets
uvicorn main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env.local   # fill in secrets
npm run dev       # http://localhost:5173
npm run build     # production build
```

## Architecture

### Request flow
1. Frontend (Supabase JS) authenticates user → gets JWT
2. `POST /files/upload` (or `/batch`) — file sent with Bearer token
3. Backend verifies JWT via `supabase.auth.get_user(token)` (`auth.py`)
4. File saved to Supabase Storage `uploads/{user_id}/{job_id}/{filename}`
5. Job row inserted into `jobs` table (status: `pending`)
6. FastAPI `BackgroundTasks` runs `process_job()` async
7. Processing: extract text → Claude Haiku PII detection → apply redactions → upload to `processed/` bucket
8. Job status updated to `done` (or `error`)
9. Frontend polls `GET /files/{job_id}` every 3s until done
10. Download via signed Supabase Storage URL (5-min expiry)

### Key files
- `backend/main.py` — all routes + `process_job()` background worker
- `backend/processors/pii_detector.py` — Gemini 2.5 Flash call with `response_mime_type=application/json`; chunks text >30k chars
- `backend/processors/pdf_processor.py` — PyMuPDF `search_for()` + `add_redact_annot()` (handles RTL Hebrew)
- `backend/processors/docx_processor.py` — replaces PII spans with `████` runs + black shading XML
- `backend/storage.py` — Supabase Storage helpers (upload/download/signed URLs)
- `frontend/src/lib/api.ts` — axios client; auto-attaches Supabase token per request
- `frontend/src/pages/Dashboard.tsx` — polling loop for in-progress jobs
- `supabase/migrations/001_init.sql` — schema + RLS policies

### Auth model
- Backend uses **service role key** (bypasses RLS) only in background processing and admin reads
- All user-facing routes go through `get_current_user()` which calls `supabase.auth.get_user(token)`
- Storage paths are namespaced by `user_id` — users cannot access each other's files

## Deployment

### Supabase setup
1. Create project at supabase.com
2. Run `supabase/migrations/001_init.sql` in SQL editor
3. Create Storage buckets: `uploads` and `processed` (both private)
4. Add Storage RLS policies: authenticated users can read/write `{user_id}/*` in both buckets

### Railway setup
1. Connect GitHub repo to Railway
2. Create two services: `backend` (root: `/backend`) and `frontend` (root: `/frontend`)
3. Set env vars per `.env.example` files
4. Frontend build args: `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`

### Environment variables
**Backend** (Railway): `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, `GOOGLE_API_KEY`, `ALLOWED_ORIGINS`
**Frontend** (Railway build args): `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`

## Cost model
Gemini 2.5 Flash at $0.30/$2.50 per M tokens (input/output). Free tier available in Google AI Studio for dev/testing.
Typical 2-page document: ~1,500 input + ~200 output tokens → **~$0.0005 per document**.
1,000 documents/month ≈ **$0.50** in LLM costs (~3x cheaper than Claude Haiku).
