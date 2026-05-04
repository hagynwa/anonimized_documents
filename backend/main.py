import io
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from auth import get_current_user
from config import settings
from database import service_client
import storage as store
from processors import pii_detector, pdf_processor, docx_processor

app = FastAPI(title="Document Anonymizer API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
User = Annotated[dict, Depends(get_current_user)]


# ── Health ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


# ── Job models ───────────────────────────────────────────────────────────────

class JobResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    status: str
    pii_count: int
    created_at: str
    processed_at: str | None = None
    error_message: str | None = None


# ── Upload ───────────────────────────────────────────────────────────────────

@app.post("/files/upload", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_file(
    background_tasks: BackgroundTasks,
    user: User,
    file: UploadFile = File(...),
):
    _validate_file(file)
    data = await file.read()
    _validate_size(data)

    job_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix.lower()

    original_path = store.upload_original(user["id"], job_id, file.filename, data)

    job = (
        service_client.table("jobs")
        .insert(
            {
                "id": job_id,
                "user_id": user["id"],
                "filename": file.filename,
                "file_type": ext.lstrip("."),
                "file_size": len(data),
                "status": "pending",
                "original_path": original_path,
            }
        )
        .execute()
        .data[0]
    )

    background_tasks.add_task(process_job, job_id, data, ext, file.filename, user["id"])
    return _to_response(job)


@app.post("/files/batch", status_code=status.HTTP_202_ACCEPTED)
async def upload_batch(
    background_tasks: BackgroundTasks,
    user: User,
    files: list[UploadFile] = File(...),
):
    if len(files) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 files per batch")

    results = []
    for file in files:
        _validate_file(file)
        data = await file.read()
        _validate_size(data)

        job_id = str(uuid.uuid4())
        ext = Path(file.filename).suffix.lower()

        original_path = store.upload_original(user["id"], job_id, file.filename, data)
        job = (
            service_client.table("jobs")
            .insert(
                {
                    "id": job_id,
                    "user_id": user["id"],
                    "filename": file.filename,
                    "file_type": ext.lstrip("."),
                    "file_size": len(data),
                    "status": "pending",
                    "original_path": original_path,
                }
            )
            .execute()
            .data[0]
        )

        background_tasks.add_task(process_job, job_id, data, ext, file.filename, user["id"])
        results.append(_to_response(job))

    return {"jobs": results}


# ── List / Status / Download / Delete ────────────────────────────────────────

@app.get("/files", response_model=list[JobResponse])
def list_jobs(user: User):
    rows = (
        service_client.table("jobs")
        .select("*")
        .eq("user_id", user["id"])
        .order("created_at", desc=True)
        .limit(100)
        .execute()
        .data
    )
    return [_to_response(r) for r in rows]


@app.get("/files/{job_id}", response_model=JobResponse)
def get_job(job_id: str, user: User):
    row = _get_job_or_404(job_id, user["id"])
    return _to_response(row)


@app.get("/files/{job_id}/download")
def download_file(job_id: str, user: User):
    row = _get_job_or_404(job_id, user["id"])
    if row["status"] != "done":
        raise HTTPException(status_code=409, detail="File is not ready yet")
    if not row.get("processed_path"):
        raise HTTPException(status_code=404, detail="Processed file not found")

    signed_url = store.get_signed_download_url(row["processed_path"])
    return {"download_url": signed_url, "filename": f"redacted_{row['filename']}"}


@app.delete("/files/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, user: User):
    row = _get_job_or_404(job_id, user["id"])
    store.delete_files(row.get("original_path"), row.get("processed_path"))
    service_client.table("jobs").delete().eq("id", job_id).execute()


# ── Background processing ─────────────────────────────────────────────────────

def process_job(job_id: str, data: bytes, ext: str, filename: str, user_id: str) -> None:
    _update_job(job_id, {"status": "processing"})

    try:
        # 1. Convert .doc → .docx if needed
        if ext == ".doc":
            try:
                data = docx_processor.convert_doc_to_docx(data)
                ext = ".docx"
                filename = Path(filename).stem + ".docx"
            except RuntimeError as e:
                raise RuntimeError(f"DOC conversion failed: {e}") from e

        # 2. Extract text
        if ext == ".pdf":
            text = pdf_processor.extract_text(data)
        else:
            text = docx_processor.extract_text(data)

        # 3. Detect PII
        entities = pii_detector.detect_pii(text)

        # 4. Apply redactions
        if ext == ".pdf":
            redacted = pdf_processor.redact_pdf(data, entities)
        else:
            redacted = docx_processor.redact_docx(data, entities)

        # 5. Upload redacted file
        out_filename = f"redacted_{filename}"
        processed_path = store.upload_processed(user_id, job_id, out_filename, redacted)

        _update_job(
            job_id,
            {
                "status": "done",
                "processed_path": processed_path,
                "pii_count": len(entities),
                "processed_at": "now()",
            },
        )

    except Exception as exc:
        _update_job(job_id, {"status": "error", "error_message": str(exc)[:500]})


# ── Helpers ───────────────────────────────────────────────────────────────────

def _validate_file(file: UploadFile) -> None:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, DOCX, DOC",
        )


def _validate_size(data: bytes) -> None:
    if len(data) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.max_file_size_mb}MB",
        )


def _get_job_or_404(job_id: str, user_id: str) -> dict:
    rows = (
        service_client.table("jobs")
        .select("*")
        .eq("id", job_id)
        .eq("user_id", user_id)
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Job not found")
    return rows[0]


def _update_job(job_id: str, updates: dict) -> None:
    service_client.table("jobs").update(updates).eq("id", job_id).execute()


def _to_response(row: dict) -> JobResponse:
    return JobResponse(
        id=row["id"],
        filename=row["filename"],
        file_type=row["file_type"],
        status=row["status"],
        pii_count=row.get("pii_count") or 0,
        created_at=str(row["created_at"]),
        processed_at=str(row["processed_at"]) if row.get("processed_at") else None,
        error_message=row.get("error_message"),
    )
