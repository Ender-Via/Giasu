from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.constants import ROLE_TUTOR
from app.core.file_storage import FileStorage, get_file_storage
from app.core.file_validation import MAX_AVATAR_BYTES, IncomingFile
from app.db.session import get_db
from app.repositories.tutor_avatars import TutorAvatarRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.tutor_avatars import TutorAvatarResponse
from app.services.tutor_avatars import TutorAvatarService, TutorAvatarUrls

router = APIRouter(prefix="/api/tutor-avatars", tags=["TutorAvatars"])

TutorUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR))]


def get_avatar_urls(
    storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> TutorAvatarUrls:
    return TutorAvatarUrls(storage)


def get_tutor_avatar_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> TutorAvatarService:
    return TutorAvatarService(TutorAvatarRepository(db), storage)


Service = Annotated[TutorAvatarService, Depends(get_tutor_avatar_service)]


@router.get("/mine")
def get_my_avatar(user: TutorUser, service: Service) -> ApiResponse[TutorAvatarResponse]:
    return ApiResponse[TutorAvatarResponse].ok(service.get_mine(user.userId))


@router.put("/mine")
def replace_my_avatar(
    user: TutorUser, service: Service, file: Annotated[UploadFile | None, File()] = None
) -> ApiResponse[TutorAvatarResponse]:
    incoming = (
        IncomingFile(file_name=file.filename or "", data=file.file.read(MAX_AVATAR_BYTES + 1))
        if file is not None
        else None
    )
    return ApiResponse[TutorAvatarResponse].ok(service.replace(user.userId, incoming))
