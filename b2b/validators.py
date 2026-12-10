import os

from django.core.exceptions import ValidationError

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".doc", ".docx", ".xls", ".xlsx", ".dwg", ".dxf", ".step", ".stp", ".zip"}
MAX_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_upload(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise ValidationError("Unsupported file type / Desteklenmeyen dosya türü: %(ext)s", params={"ext": ext})
    if f.size > MAX_BYTES:
        raise ValidationError("File too large (max 10 MB) / Dosya çok büyük (en fazla 10 MB).")
