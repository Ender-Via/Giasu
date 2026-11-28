from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.constants import ROLE_TUTOR
from app.db.session import get_db
from app.repositories.recruitment import RecruitmentRepository
from app.repositories.subjects import SubjectRepository
from app.repositories.tutor_search import TutorSearchRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.tutor_search import PageQuery, SavedRequestPage, SearchPage, SearchQuery
from app.services.tutor_search import TutorSearchService

router = APIRouter(prefix="/api", tags=["Tutor Search"])
TutorUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR))]


def get_tutor_search_service(db: Annotated[Session, Depends(get_db)]) -> TutorSearchService:
    return TutorSearchService(
        TutorSearchRepository(db), RecruitmentRepository(db), SubjectRepository(db)
    )


SearchService = Annotated[TutorSearchService, Depends(get_tutor_search_service)]


@router.get("/tutor-requests/search")
def search_requests(
    query: Annotated[SearchQuery, Query()], user: TutorUser, service: SearchService
) -> ApiResponse[SearchPage]:
    return ApiResponse[SearchPage].ok(service.search(user.userId, query))


@router.get("/saved-tutor-requests")
def list_saved_requests(
    query: Annotated[PageQuery, Query()], user: TutorUser, service: SearchService
) -> ApiResponse[SavedRequestPage]:
    return ApiResponse[SavedRequestPage].ok(
        service.list_saved(user.userId, query.page, query.pageSize)
    )


@router.put("/saved-tutor-requests/{requestId}")
def save_request(requestId: UUID, user: TutorUser, service: SearchService) -> ApiResponse[None]:
    service.save(user.userId, requestId)
    return ApiResponse[None].ok(None)


@router.delete("/saved-tutor-requests/{requestId}")
def unsave_request(requestId: UUID, user: TutorUser, service: SearchService) -> ApiResponse[None]:
    service.unsave(user.userId, requestId)
    return ApiResponse[None].ok(None)
