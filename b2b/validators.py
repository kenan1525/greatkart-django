import os

from urllib.parse import urlparse

from django.core.exceptions import ValidationError

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".doc", ".docx", ".xls", ".xlsx", ".dwg", ".dxf", ".step", ".stp", ".zip"}
MAX_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_upload(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise ValidationError("Unsupported file type / Desteklenmeyen dosya türü: %(ext)s", params={"ext": ext})
    if f.size > MAX_BYTES:
        raise ValidationError("File too large (max 10 MB) / Dosya çok büyük (en fazla 10 MB).")


def validate_http_url(value):
    """Only plain web links may be rendered as outbound links (no ftp:, javascript:, data: ...)."""
    if urlparse(value or "").scheme.lower() not in ("http", "https"):
        raise ValidationError("Only http:// or https:// links are allowed / Yalnızca http:// veya https:// bağlantıları kabul edilir.")
