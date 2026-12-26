from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.api.tutor_avatars import get_avatar_urls
from app.core.constants import ROLE_PARENT, ROLE_TUTOR
from app.db.session import get_db
from app.repositories.conversations import ConversationRepository
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.schemas.conversations import (
    ConversationItemResponse,
    ConversationPageResponse,
    MessageItemResponse,
    MessageListResponse,
    MessagesQuery,
    OpenConversationRequest,
    OpenConversationResponse,
    SendMessageRequest,
)
from app.services.conversations import ConversationService
from app.services.tutor_avatars import TutorAvatarUrls

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])

ParticipantUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_TUTOR, ROLE_PARENT))]


def get_conversation_service(
    db: Annotated[Session, Depends(get_db)],
    avatars: Annotated[TutorAvatarUrls, Depends(get_avatar_urls)],
) -> ConversationService:
    return ConversationService(ConversationRepository(db), avatars)


Service = Annotated[ConversationService, Depends(get_conversation_service)]


@router.post(
    "",
    responses={
        status.HTTP_200_OK: {"model": ApiResponse[OpenConversationResponse]},
        status.HTTP_201_CREATED: {"model": ApiResponse[OpenConversationResponse]},
    },
    response_model=ApiResponse[OpenConversationResponse],
)
def open_conversation(
    body: OpenConversationRequest,
    current_user: ParticipantUser,
    service: Service,
    response: Response,
) -> ApiResponse[OpenConversationResponse]:
    result, created = service.open_conversation(current_user.userId, body.applicationId)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return ApiResponse[OpenConversationResponse].ok(result)


@router.get("/mine", response_model=ApiResponse[ConversationPageResponse])
def list_my_conversations(
    current_user: ParticipantUser,
    service: Service,
    page: Annotated[int, Query(ge=1, le=2_147_483_647)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[ConversationPageResponse]:
    result = service.list_mine(current_user.userId, page=page, page_size=pageSize)
    return ApiResponse[ConversationPageResponse].ok(result)


@router.get("/{conversation_id}", response_model=ApiResponse[ConversationItemResponse])
def get_conversation(
    conversation_id: UUID, current_user: ParticipantUser, service: Service
) -> ApiResponse[ConversationItemResponse]:
    result = service.get_detail(current_user.userId, conversation_id)
    return ApiResponse[ConversationItemResponse].ok(result)


@router.get("/{conversation_id}/messages", response_model=ApiResponse[MessageListResponse])
def list_messages(
    conversation_id: UUID,
    query: Annotated[MessagesQuery, Query()],
    current_user: ParticipantUser,
    service: Service,
) -> ApiResponse[MessageListResponse]:
    result = service.list_messages(
        current_user.userId,
        conversation_id,
        after=query.after,
        after_id=query.afterId,
        before=query.before,
        before_id=query.beforeId,
        limit=query.limit,
    )
    return ApiResponse[MessageListResponse].ok(result)


@router.post(
    "/{conversation_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[MessageItemResponse],
)
def send_message(
    conversation_id: UUID,
    body: SendMessageRequest,
    current_user: ParticipantUser,
    service: Service,
) -> ApiResponse[MessageItemResponse]:
    result = service.send_message(current_user.userId, conversation_id, body.content)
    return ApiResponse[MessageItemResponse].ok(result)
