from uuid import UUID

from app.core.clock import as_utc, utc_now
from app.core.recruitment_status import TutorRequestStatus
from app.db.models import SavedTutorRequest
from app.repositories.recruitment import RecruitmentRepository
from app.repositories.subjects import SubjectRepository
from app.repositories.tutor_search import RankedRequest, TutorSearchRepository
from app.schemas.recruitment import MatchingBreakdown, TutorRequestPublicResponse
from app.schemas.tutor_search import (
    SavedRequestItem,
    SavedRequestPage,
    SearchItem,
    SearchPage,
    SearchQuery,
)
from app.services.errors import InvalidInputError, NotFoundError
from app.services.recruitment import REQUEST_NOT_FOUND
from app.services.tutor_request_mapping import summarize_request


def _breakdown(hit: RankedRequest) -> MatchingBreakdown | None:
    if hit.subject_score is None or hit.area_score is None or hit.fee_score is None:
        return None
    return MatchingBreakdown(subject=hit.subject_score, area=hit.area_score, fee=hit.fee_score)


def _search_item(hit: RankedRequest, breakdown: MatchingBreakdown | None) -> SearchItem:
    return SearchItem(
        **summarize_request(hit.request).model_dump(),
        isSaved=hit.is_saved,
        hasOpenApplication=hit.has_open_application,
        matchingScore=breakdown.subject + breakdown.area + breakdown.fee if breakdown else None,
    )


class TutorSearchService:
    def __init__(
        self,
        search: TutorSearchRepository,
        requests: RecruitmentRepository,
        subjects: SubjectRepository,
    ) -> None:
        self.repository = search
        self.requests = requests
        self.subjects = subjects

    def search(self, tutor_id: UUID, query: SearchQuery) -> SearchPage:
        if query.subjectId is not None and not self.subjects.find_by_ids([query.subjectId]):
            raise InvalidInputError(errors=["Môn học không có trong danh mục."])
        profile = self.repository.scoring_profile(tutor_id)
        hits, total = self.repository.search(tutor_id, query, profile)
        return SearchPage(
            items=[_search_item(hit, _breakdown(hit)) for hit in hits],
            page=query.page,
            pageSize=query.pageSize,
            totalCount=total,
            scoringProfileId=profile.id if profile else None,
        )

    def get_detail(self, tutor_id: UUID, request_id: UUID) -> TutorRequestPublicResponse:
        profile = self.repository.scoring_profile(tutor_id)
        hit = self.repository.recruiting_detail(tutor_id, request_id, profile)
        if hit is None:
            raise NotFoundError(REQUEST_NOT_FOUND)
        breakdown = _breakdown(hit)
        return TutorRequestPublicResponse(
            **_search_item(hit, breakdown).model_dump(),
            matchingBreakdown=breakdown,
            scoringProfileId=profile.id if profile else None,
        )

    def list_saved(self, tutor_id: UUID, page: int, page_size: int) -> SavedRequestPage:
        rows, total = self.repository.list_saved(tutor_id, page, page_size)
        return SavedRequestPage(
            items=[
                SavedRequestItem(
                    **summarize_request(saved.request).model_dump(),
                    hasOpenApplication=has_open,
                    savedAtUtc=as_utc(saved.saved_at),
                    isAvailable=saved.request.status == TutorRequestStatus.RECRUITING,
                )
                for saved, has_open in rows
            ],
            page=page,
            pageSize=page_size,
            totalCount=total,
        )

    def save(self, tutor_id: UUID, request_id: UUID) -> None:
        request = self.requests.get_request(request_id, recruiting_only=True, for_update=True)
        if request is None:
            raise NotFoundError(REQUEST_NOT_FOUND)
        if not self.repository.has_tutor(tutor_id):
            raise NotFoundError("Không tìm thấy tài khoản gia sư.")
        if self.repository.find_saved(tutor_id, request_id) is None:
            self.repository.add(
                SavedTutorRequest(tutor_id=tutor_id, request_id=request_id, saved_at=utc_now())
            )
        self.repository.commit()

    def unsave(self, tutor_id: UUID, request_id: UUID) -> None:
        self.repository.delete_saved(tutor_id, request_id)
        self.repository.commit()
