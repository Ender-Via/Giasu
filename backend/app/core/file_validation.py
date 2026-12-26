import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Final

from app.core.image_integrity import is_intact_image

MAX_EVIDENCE_BYTES: Final = 5 * 1024 * 1024
MAX_AVATAR_BYTES: Final = 2 * 1024 * 1024
MAX_FILE_NAME_LENGTH: Final = 255

_SIGNATURES: Final = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"%PDF-", "application/pdf"),
)
_EXTENSIONS: Final = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}
STORAGE_EXTENSIONS: Final = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/pdf": ".pdf",
}


@dataclass(frozen=True)
class IncomingFile:
    file_name: str
    data: bytes


@dataclass(frozen=True)
class ValidatedFile:
    file_name: str
    content_type: str
    data: bytes

    @property
    def size_bytes(self) -> int:
        return len(self.data)


def clean_file_name(raw_name: str | None) -> str:
    name = unicodedata.normalize("NFC", raw_name or "").strip()
    name = PureWindowsPath(PurePosixPath(name).name).name
    return name[:MAX_FILE_NAME_LENGTH] or "tep-minh-chung"


def detect_content_type(data: bytes) -> str | None:
    for signature, content_type in _SIGNATURES:
        if data.startswith(signature):
            return content_type
    return None


def _matching_content_type(name: str, data: bytes) -> str | None:
    """Trả loại tệp khi nội dung khớp với đuôi tệp, ngược lại trả None."""
    detected = detect_content_type(data)
    by_extension = _EXTENSIONS.get(PurePosixPath(name).suffix.lower())
    return detected if detected == by_extension else None


def validate_evidence_file(incoming: IncomingFile) -> tuple[ValidatedFile | None, str | None]:
    name = clean_file_name(incoming.file_name)
    if len(incoming.data) > MAX_EVIDENCE_BYTES:
        return None, f"Tệp '{name}' vượt quá 5 MB."

    detected = _matching_content_type(name, incoming.data)
    if detected is None:
        return None, f"Tệp '{name}' không đúng định dạng JPG, PNG hoặc PDF."

    return ValidatedFile(file_name=name, content_type=detected, data=incoming.data), None


def validate_avatar_file(incoming: IncomingFile) -> tuple[ValidatedFile | None, str | None]:
    name = clean_file_name(incoming.file_name)
    if len(incoming.data) > MAX_AVATAR_BYTES:
        return None, f"Ảnh '{name}' vượt quá 2 MB."

    detected = _matching_content_type(name, incoming.data)
    if detected not in ("image/jpeg", "image/png"):
        return None, f"Ảnh '{name}' không đúng định dạng JPG hoặc PNG."
    if not is_intact_image(incoming.data, detected):
        return None, f"Ảnh '{name}' bị hỏng hoặc không đọc được."

    return ValidatedFile(file_name=name, content_type=detected, data=incoming.data), None
