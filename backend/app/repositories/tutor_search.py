from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Integer, and_, case, delete, func, literal, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, joinedload, selectinload
from sqlalchemy.sql import ColumnElement

from app.core.constants import TeachingMode, TutorProfileStatus
from app.core.recruitment_status import TutorApplicationStatus, TutorRequestStatus
from app.core.wards import normalize_ward
from app.db.models import SavedTutorRequest, Tutor, TutorApplication, TutorProfile, TutorRequest
from app.schemas.tutor_search import SearchQuery

ONLINE_MODES = (TeachingMode.ONLINE, TeachingMode.BOTH)
ScoreColumns = tuple[
    ColumnElement[int | None], ColumnElement[int | None], ColumnElement[int | None]
]


@dataclass(frozen=True)
class RankedRequest:
    request: TutorRequest
    is_saved: bool
    has_open_application: bool
    subject_score: int | None
    area_score: int | None
    fee_score: int | None


def _open_application(tutor_id: UUID, request_id: InstrumentedAttribute[UUID]):
    return (
        select(TutorApplication.id)
        .where(
            TutorApplication.tutor_id == tutor_id,
            TutorApplication.request_id == request_id,
            TutorApplication.status.in_(TutorApplicationStatus.OPEN),
        )
        .exists()
    )


def _saved_request(tutor_id: UUID):
    return (
        select(SavedTutorRequest.request_id)
        .where(
            SavedTutorRequest.tutor_id == tutor_id,
            SavedTutorRequest.request_id == TutorRequest.id,
        )
        .exists()
    )


def _match_scores(profile: TutorProfile | None) -> ScoreColumns:
    if profile is None:
        no_score = literal(None, type_=Integer)
        return no_score, no_score, no_score

    # D25 và FR-08, tính ở DB để xếp hạng chung trước khi phân trang.
    subject = case(
        (TutorRequest.subject_id.in_([item.id for item in profile.subjects]), 50), else_=0
    )
    same_province = TutorRequest.province == profile.province
    wards = {key for ward in profile.teaching_wards if (key := normalize_ward(ward)) is not None}
    area = case(
        (
            and_(
                literal(profile.teaching_mode in ONLINE_MODES),
                TutorRequest.teaching_mode.in_(ONLINE_MODES),
            ),
            30,
        ),
        (and_(same_province, TutorRequest.ward_key.in_(wards)), 30),
        (same_province, 15),
        else_=0,
    )
    expected_fee = profile.expected_fee_per_session
    fee = case(
        (and_(TutorRequest.min_fee <= expected_fee, TutorRequest.max_fee >= expected_fee), 20),
        (
            or_(
                and_(
                    TutorRequest.min_fee > expected_fee,
                    5 * (TutorRequest.min_fee - expected_fee) <= TutorRequest.min_fee,
                ),
                and_(
                    TutorRequest.max_fee < expected_fee,
                    5 * (expected_fee - TutorRequest.max_fee) <= TutorRequest.max_fee,
                ),
            ),
            10,
        ),
        else_=0,
    )
    return subject, area, fee


def _search_filters(query: SearchQuery):
    filters = [TutorRequest.status == TutorRequestStatus.RECRUITING]
    if query.subjectId is not None:
        filters.append(TutorRequest.subject_id == query.subjectId)
    if query.educationLevel is not None:
        filters.append(TutorRequest.education_level == query.educationLevel)
    if query.teachingMode is not None:
        filters.append(TutorRequest.teaching_mode.in_((query.teachingMode, TeachingMode.BOTH)))
    if query.province is not None:
        filters.append(
            or_(
                TutorRequest.province == query.province,
                TutorRequest.teaching_mode == TeachingMode.ONLINE,
            )
        )
    if query.ward is not None:
        filters.append(TutorRequest.ward_key == query.ward)
    if query.feeFrom is not None:
        filters.append(TutorRequest.max_fee >= query.feeFrom)
    if query.feeTo is not None:
        filters.append(TutorRequest.min_fee <= query.feeTo)
    return filters


class TutorSearchRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def scoring_profile(self, tutor_id: UUID) -> TutorProfile | None:
        statement = (
            select(TutorProfile)
            .where(
                TutorProfile.tutor_id == tutor_id,
                TutorProfile.is_default.is_(True),
                TutorProfile.status == TutorProfileStatus.APPROVED,
            )
            .options(selectinload(TutorProfile.subjects))
        )
        return self.db.scalar(statement)

    def search(
        self, tutor_id: UUID, query: SearchQuery, profile: TutorProfile | None
    ) -> tuple[list[RankedRequest], int]:
        filters = _search_filters(query)
        total = self.db.scalar(select(func.count()).select_from(TutorRequest).where(*filters)) or 0
        offset = (query.page - 1) * query.pageSize
        if total == 0 or offset >= total:
            return [], total
        scores = _match_scores(profile)
        newest = (TutorRequest.reviewed_at.desc().nulls_last(), TutorRequest.id.desc())
        ordering = ((scores[0] + scores[1] + scores[2]).desc(), *newest)
        statement = (
            self._ranked_statement(tutor_id, scores)
            .where(*filters)
            .order_by(*(ordering if profile is not None and query.sort == "match" else newest))
            .offset(offset)
            .limit(query.pageSize)
        )
        return [RankedRequest(*row) for row in self.db.execute(statement)], total

    def recruiting_detail(
        self, tutor_id: UUID, request_id: UUID, profile: TutorProfile | None
    ) -> RankedRequest | None:
        statement = self._ranked_statement(tutor_id, _match_scores(profile)).where(
            TutorRequest.id == request_id, TutorRequest.status == TutorRequestStatus.RECRUITING
        )
        row = self.db.execute(statement).one_or_none()
        return RankedRequest(*row) if row is not None else None

    def list_saved(
        self, tutor_id: UUID, page: int, page_size: int
    ) -> tuple[list[tuple[SavedTutorRequest, bool]], int]:
        scope = SavedTutorRequest.tutor_id == tutor_id
        total = (
            self.db.scalar(select(func.count()).select_from(SavedTutorRequest).where(scope)) or 0
        )
        offset = (page - 1) * page_size
        if total == 0 or offset >= total:
            return [], total
        statement = (
            select(SavedTutorRequest, _open_application(tutor_id, SavedTutorRequest.request_id))
            .where(scope)
            .options(
                joinedload(SavedTutorRequest.request).joinedload(TutorRequest.student),
                joinedload(SavedTutorRequest.request).joinedload(TutorRequest.subject),
            )
            .order_by(SavedTutorRequest.saved_at.desc(), SavedTutorRequest.request_id.desc())
            .offset(offset)
            .limit(page_size)
        )
        return [(saved, has_open) for saved, has_open in self.db.execute(statement)], total

    def has_tutor(self, tutor_id: UUID) -> bool:
        return self.db.get(Tutor, tutor_id) is not None

    def find_saved(self, tutor_id: UUID, request_id: UUID) -> SavedTutorRequest | None:
        return self.db.get(SavedTutorRequest, (tutor_id, request_id))

    def add(self, saved: SavedTutorRequest) -> None:
        self.db.add(saved)

    def delete_saved(self, tutor_id: UUID, request_id: UUID) -> None:
        self.db.execute(
            delete(SavedTutorRequest).where(
                SavedTutorRequest.tutor_id == tutor_id, SavedTutorRequest.request_id == request_id
            )
        )

    def commit(self) -> None:
        self.db.commit()

    @staticmethod
    def _ranked_statement(tutor_id: UUID, scores: ScoreColumns):
        return select(
            TutorRequest,
            _saved_request(tutor_id),
            _open_application(tutor_id, TutorRequest.id),
            *scores,
        ).options(joinedload(TutorRequest.student), joinedload(TutorRequest.subject))
