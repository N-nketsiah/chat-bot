import os
import uuid
from typing import Optional
from fastapi import UploadFile
from app.settings import settings


def ensure_upload_dir() -> None:
    os.makedirs(settings.upload_dir, exist_ok=True)


def save_upload(file: UploadFile) -> tuple[str, str, int, Optional[str]]:
    ensure_upload_dir()
    original_name = file.filename or "upload"
    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    path = os.path.join(settings.upload_dir, stored_name)

    size = 0
    text_content = None

    with open(path, "wb") as out:
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > settings.max_upload_mb * 1024 * 1024:
                raise ValueError("File too large")
            out.write(chunk)

    if file.content_type == "text/plain":
        try:
            with open(path, "r", encoding="utf-8") as text_file:
                text_content = text_file.read(10000)
        except Exception:
            text_content = None

    return original_name, stored_name, size, text_content
