from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.db.session import get_db
from app.repositories.assessments import AssessmentRepository
from app.schemas.assessments import (
    AssessmentItemResponse,
    AssessmentListResponse,
    AssessmentWriteRequest,
)
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.services.assessments import AssessmentService

router = APIRouter(tags=["Assessments"])

ParticipantUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]
TutorUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR))]


def get_assessment_service(db: Annotated[Session, Depends(get_db)]) -> AssessmentService:
    return AssessmentService(AssessmentRepository(db))


Service = Annotated[AssessmentService, Depends(get_assessment_service)]


@router.get(
    "/api/learning-roadmaps/{roadmap_id}/assessments",
    response_model=ApiResponse[AssessmentListResponse],
)
def list_assessments(
    roadmap_id: UUID,
    current_user: ParticipantUser,
    service: Service,
) -> ApiResponse[AssessmentListResponse]:
    result = service.list_assessments(current_user.userId, roadmap_id)
    return ApiResponse[AssessmentListResponse].ok(result)


@router.post(
    "/api/learning-roadmaps/{roadmap_id}/assessments",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AssessmentItemResponse],
)
def create_assessment(
    roadmap_id: UUID,
    body: AssessmentWriteRequest,
    current_user: TutorUser,
    service: Service,
) -> ApiResponse[AssessmentItemResponse]:
    result = service.create_assessment(current_user.userId, roadmap_id, body)
    return ApiResponse[AssessmentItemResponse].ok(result)


@router.put(
    "/api/assessments/{assessment_id}",
    response_model=ApiResponse[AssessmentItemResponse],
)
def update_assessment(
    assessment_id: UUID,
    body: AssessmentWriteRequest,
    current_user: TutorUser,
    service: Service,
) -> ApiResponse[AssessmentItemResponse]:
    result = service.update_assessment(current_user.userId, assessment_id, body)
    return ApiResponse[AssessmentItemResponse].ok(result)
