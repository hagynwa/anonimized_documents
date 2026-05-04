import os
import uuid
from pathlib import Path
from database import service_client

UPLOADS_BUCKET = "uploads"
PROCESSED_BUCKET = "processed"


def upload_original(user_id: str, job_id: str, filename: str, data: bytes) -> str:
    path = f"{user_id}/{job_id}/{filename}"
    service_client.storage.from_(UPLOADS_BUCKET).upload(
        path, data, {"content-type": _mime_for(filename)}
    )
    return path


def upload_processed(user_id: str, job_id: str, filename: str, data: bytes) -> str:
    path = f"{user_id}/{job_id}/{filename}"
    service_client.storage.from_(PROCESSED_BUCKET).upload(
        path, data, {"content-type": _mime_for(filename)}
    )
    return path


def download_original(path: str) -> bytes:
    return service_client.storage.from_(UPLOADS_BUCKET).download(path)


def get_signed_download_url(path: str, expires_in: int = 300) -> str:
    """Return a signed URL valid for `expires_in` seconds."""
    response = service_client.storage.from_(PROCESSED_BUCKET).create_signed_url(
        path, expires_in
    )
    return response["signedURL"]


def delete_files(original_path: str | None, processed_path: str | None) -> None:
    if original_path:
        try:
            service_client.storage.from_(UPLOADS_BUCKET).remove([original_path])
        except Exception:
            pass
    if processed_path:
        try:
            service_client.storage.from_(PROCESSED_BUCKET).remove([processed_path])
        except Exception:
            pass


def _mime_for(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
    }.get(ext, "application/octet-stream")
