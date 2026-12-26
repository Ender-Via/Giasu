import logging
import time
from collections.abc import Iterable
from threading import Lock
from typing import Final, Protocol
from uuid import UUID, uuid4
from weakref import WeakKeyDictionary

from app.core.file_storage import SIGNED_URL_TTL_SECONDS, FileStorage, FileStorageError
from app.core.file_validation import STORAGE_EXTENSIONS, IncomingFile, validate_avatar_file
from app.repositories.tutor_avatars import TutorAvatarRepository
from app.schemas.tutor_avatars import TutorAvatarResponse
from app.services.errors import InvalidInputError, NotFoundError

logger = logging.getLogger(__name__)

MSG_TUTOR_NOT_FOUND = "Không tìm thấy tài khoản gia sư."
MSG_FILE_REQUIRED = "Vui lòng chọn một ảnh đại diện."

# Dùng lại URL đã ký trong nửa thời hạn: danh sách hội thoại tự tải lại liên tục, ký mới mỗi lần
# sẽ làm trình duyệt tải lại ảnh. URL trả ra luôn còn hiệu lực ít nhất 30 phút.
_REUSE_SECONDS: Final = SIGNED_URL_TTL_SECONDS // 2
_cache: WeakKeyDictionary[FileStorage, dict[str, tuple[str, float]]] = WeakKeyDictionary()
_cache_lock = Lock()


class HasAvatarUrl(Protocol):
    avatarUrl: str | None


class TutorAvatarUrls:
    def __init__(self, storage: FileStorage) -> None:
        self.storage = storage

    def attach(self, targets: Iterable[tuple[HasAvatarUrl, str | None]]) -> None:
        """Gắn URL ký vào response. Gọi sau khi đã kết thúc transaction vì có thể gọi Storage."""
        pairs = [(target, ref) for target, ref in targets if ref]
        urls = self.sign({ref for _, ref in pairs})
        for target, ref in pairs:
            target.avatarUrl = urls.get(ref)

    def sign(self, refs: set[str]) -> dict[str, str]:
        if not refs:
            return {}
        now = time.monotonic()
        with _cache_lock:
            cached = _cache.setdefault(self.storage, {})
            for ref in [ref for ref, (_, expires_at) in cached.items() if expires_at <= now]:
                del cached[ref]
            urls = {ref: cached[ref][0] for ref in refs if ref in cached}

        missing = sorted(refs - urls.keys())
        if missing:
            try:
                signed = self.storage.create_signed_urls(missing, SIGNED_URL_TTL_SECONDS)
            except FileStorageError:
                logger.warning("Không tạo được URL ký cho %d ảnh đại diện", len(missing))
                return urls
            with _cache_lock:
                cached.update({ref: (url, now + _REUSE_SECONDS) for ref, url in signed.items()})
            urls.update(signed)
        return urls


class TutorAvatarService:
    def __init__(self, tutors: TutorAvatarRepository, storage: FileStorage) -> None:
        self.tutors = tutors
        self.storage = storage
        self.urls = TutorAvatarUrls(storage)

    def get_mine(self, tutor_id: UUID) -> TutorAvatarResponse:
        tutor = self.tutors.get(tutor_id)
        if tutor is None:
            raise NotFoundError(MSG_TUTOR_NOT_FOUND)
        file_ref = tutor.avatar_file_ref
        self.tutors.rollback()
        return self._response(file_ref)

    def replace(self, tutor_id: UUID, incoming: IncomingFile | None) -> TutorAvatarResponse:
        if incoming is None:
            raise InvalidInputError(errors=[MSG_FILE_REQUIRED])
        validated, error = validate_avatar_file(incoming)
        if validated is None:
            raise InvalidInputError(errors=[error or MSG_FILE_REQUIRED])
        if self.tutors.get(tutor_id) is None:
            raise NotFoundError(MSG_TUTOR_NOT_FOUND)
        self.tutors.rollback()

        # Mỗi lần đổi dùng đường dẫn mới để URL ký cũ không trỏ nhầm sang ảnh mới.
        path = f"tutor-avatars/{tutor_id}/{uuid4()}{STORAGE_EXTENSIONS[validated.content_type]}"
        self.storage.upload(path, validated.data, validated.content_type)
        try:
            tutor = self.tutors.get(tutor_id, for_update=True)
            if tutor is None:
                raise NotFoundError(MSG_TUTOR_NOT_FOUND)
            previous = tutor.avatar_file_ref
            tutor.avatar_file_ref = path
            self.tutors.commit()
        except Exception:
            self.tutors.rollback()
            self._delete_quietly(path)
            raise

        if previous:
            self._delete_quietly(previous)
        return self._response(path)

    def _response(self, file_ref: str | None) -> TutorAvatarResponse:
        response = TutorAvatarResponse()
        self.urls.attach([(response, file_ref)])
        return response

    def _delete_quietly(self, path: str) -> None:
        try:
            self.storage.delete([path])
        except FileStorageError:
            logger.warning("Không xóa được ảnh đại diện trên Storage, cần dọn tay: %s", path)
