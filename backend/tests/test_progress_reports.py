from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import VIETNAM_TIMEZONE
from app.core.constants import NotificationType
from app.core.email_sender import LoggingEmailSender
from app.db.models import (
    Assessment,
    ClassSession,
    LearningRoadmap,
    Notification,
    ProgressReport,
    RoadmapPlanItem,
)
from app.repositories.notifications import NotificationRepository
from app.repositories.progress_reports import ProgressReportRepository
from app.services.notifications import NotificationService
from app.services.progress_reports import ProgressReportService
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory
from tests.test_tutor_recruitment import seed_application

pytestmark = pytest.mark.anyio
ROADMAPS = "/api/learning-roadmaps"


def _vn_utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=VIETNAM_TIMEZONE).astimezone(
        timezone.utc
    )


@pytest.fixture
def progress_setup(db_session: Session, tutor, profile_factory, requests_factory):
    parent, create_request = requests_factory
    profile = profile_factory(tutor)

    def create_roadmap(
        *,
        status: str = "Active",
        start_date: date = date(2026, 11, 16),
        plan_weeks: SequenceTuple | list[tuple[int, bool]] | None = None,
    ) -> tuple[LearningRoadmap, list[RoadmapPlanItem]]:
        now = datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)
        request = create_request(status="Hired")
        application = seed_application(db_session, profile, request, "Hired")
        roadmap = LearningRoadmap(
            id=uuid4(),
            application_id=application.id,
            tutor_id=tutor.user_id,
            parent_id=parent.user_id,
            student_id=request.student_id,
            subject_id=request.subject_id,
            goal="Đạt 8.5 điểm Toán cuối học kỳ 1.",
            schedule_slots=[{"dayOfWeek": 2, "startTime": "19:00", "endTime": "20:30"}],
            schedule_note=None,
            fee_per_session=200_000,
            start_date=start_date,
            end_date=None,
            status=status,
            parent_feedback=None,
            submitted_at=now,
            approved_at=now if status in ("Active", "Ended") else None,
            created_at=now,
            updated_at=now,
        )
        db_session.add(roadmap)
        db_session.flush()

        items: list[RoadmapPlanItem] = []
        weeks = (
            plan_weeks
            if plan_weeks is not None
            else [(1, True), (2, True), (3, True), (4, False)]
        )
        for week_number, is_done in weeks:
            item = RoadmapPlanItem(
                id=uuid4(),
                roadmap_id=roadmap.id,
                week_number=week_number,
                planned_content=f"Nội dung tuần {week_number}",
                planned_sessions=2,
                is_done=is_done,
            )
            db_session.add(item)
            items.append(item)

        db_session.commit()
        return roadmap, items

    return parent, tutor, create_roadmap


SequenceTuple = tuple[tuple[int, bool], ...]


async def test_ac_progress_04_tao_bao_cao_theo_khoang_ngay(  # AC-PROGRESS-04, FR-22, D35, CC-04
    client, db_session: Session, progress_setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = _vn_utc(2026, 12, 5, 10, 0)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: now)
    parent, tutor, create_roadmap = progress_setup
    roadmap, _ = create_roadmap(
        status="Active",
        start_date=date(2026, 11, 16),
        plan_weeks=[(1, True), (2, True), (3, True), (4, False)],
    )

    for day, status in (
        (23, "Completed"),
        (25, "Completed"),
        (30, "Completed"),
        (27, "Disputed"),
        (20, "Completed"),
    ):
        month = 11
        start = _vn_utc(2026, month, day, 19, 0)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                scheduled_start_at=start,
                scheduled_end_at=start + timedelta(minutes=90),
                status=status,
                taught_content="Nội dung buổi học đã dạy.",
                understanding_level=4,
                recorded_at=start + timedelta(hours=2),
                confirmed_at=start + timedelta(hours=3) if status == "Completed" else None,
                created_at=start,
                updated_at=start,
            )
        )

    score_rows = (
        (date(2026, 11, 24), Decimal("7.50")),
        (date(2026, 12, 2), Decimal("8.50")),
    )
    for test_day, score in score_rows:
        db_session.add(
            Assessment(
                id=uuid4(),
                roadmap_id=roadmap.id,
                title=f"Kiểm tra {test_day}",
                test_date=test_day,
                score=score,
                target_score=Decimal("8.50"),
                created_at=now,
                updated_at=now,
            )
        )
    db_session.commit()

    url = f"{ROADMAPS}/{roadmap.id}/progress-reports"
    created_1 = await client.post(
        url,
        headers=tutor.headers,
        json={
            "periodStart": "2026-11-23",
            "periodEnd": "2026-12-05",
            "tutorComment": "  Học sinh làm bài tập đầy đủ.  ",
            "sessionsCompleted": 99,
            "averageScore": 10,
        },
    )
    assert created_1.status_code == 201, created_1.text
    data_1 = created_1.json()["data"]
    assert data_1["sessionsCompleted"] == 3
    assert data_1["sessionSummary"] == {
        "total": 4,
        "completed": 3,
        "disputed": 1,
        "pendingConfirm": 0,
        "scheduled": 0,
        "cancelled": 0,
        "completionPercent": 75,
        "averageUnderstanding": 4,
    }
    assert data_1["planCompletionPercent"] == 75.0
    assert data_1["averageScore"] == 8.0
    assert data_1["isBehindSchedule"] is False
    assert data_1["tutorComment"] == "Học sinh làm bài tập đầy đủ."
    assert data_1["isAuto"] is False

    created_2 = await client.post(
        url,
        headers=tutor.headers,
        json={
            "periodStart": "2026-11-16",
            "periodEnd": "2026-11-22",
            "tutorComment": "   ",
        },
    )
    assert created_2.status_code == 201, created_2.text
    assert created_2.json()["data"]["sessionsCompleted"] == 1
    assert created_2.json()["data"]["averageScore"] is None
    assert created_2.json()["data"]["tutorComment"] is None

    notifications = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == parent.user_id,
                Notification.type == NotificationType.PROGRESS,
            )
        )
    )
    assert len(notifications) == 2
    assert all(n.link == f"/parent/roadmaps/{roadmap.id}?tab=progress" for n in notifications)

    listed = await client.get(url, headers=parent.headers)
    assert listed.status_code == 200, listed.text
    body = listed.json()["data"]
    assert body["totalCount"] == 2
    assert body["items"][0]["sessionSummary"] == data_1["sessionSummary"]
    assert body["items"][1]["sessionSummary"]["total"] == 1
    disputed = db_session.scalar(select(ClassSession).where(ClassSession.status == "Disputed"))
    disputed.status = "Completed"
    disputed.understanding_level = 2
    disputed.confirmed_at = now
    db_session.commit()
    refreshed = await client.get(url, headers=tutor.headers)
    latest = refreshed.json()["data"]["items"][0]
    assert latest["sessionsCompleted"] == 3  # Số liệu lúc gửi vẫn giữ nguyên.
    assert latest["sessionSummary"]["completed"] == 4
    assert latest["sessionSummary"]["completionPercent"] == 100
    assert latest["sessionSummary"]["averageUnderstanding"] == 3.5
    assert [item["periodEnd"] for item in body["items"]] == ["2026-12-05", "2026-11-22"]
    assert body["scheduleStatus"] == {
        "isBehindSchedule": False,
        "overdueWeeks": [],
        "lagWeeks": 0,
    }


async def test_ac_progress_05_bao_cao_sai_du_lieu_hoac_sai_quyen(  # AC-PROGRESS-05, FR-22
    client, db_session: Session, make_account, other_tutor, progress_setup, monkeypatch
) -> None:
    now = _vn_utc(2026, 12, 5, 10, 0)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: now)
    parent, tutor, create_roadmap = progress_setup
    active_roadmap, _ = create_roadmap(status="Active", start_date=date(2026, 12, 1))
    ended_roadmap, _ = create_roadmap(status="Ended", start_date=date(2026, 12, 1))

    outsider_tutor = other_tutor
    admin = make_account(1)

    active_url = f"{ROADMAPS}/{active_roadmap.id}/progress-reports"
    ended_url = f"{ROADMAPS}/{ended_roadmap.id}/progress-reports"

    bad_cases = (
        {"periodStart": "2026-12-04", "periodEnd": "2026-12-03"},
        {"periodStart": "2026-12-01", "periodEnd": "2026-12-06"},
        {"periodStart": "2026-11-30", "periodEnd": "2026-12-05"},
        {"periodStart": "2026-12-01", "periodEnd": "2026-12-05", "tutorComment": "A" * 1001},
    )
    for payload in bad_cases:
        res = await client.post(active_url, headers=tutor.headers, json=payload)
        assert res.status_code == 400, res.text

    res_wrong_type = await client.post(
        active_url,
        headers=tutor.headers,
        json={"periodStart": "2026-12-01", "periodEnd": "2026-12-05", "tutorComment": 123},
    )
    assert res_wrong_type.status_code == 400
    assert res_wrong_type.json()["errors"] == ["Nhận xét (tutorComment) phải là chuỗi ký tự."]

    res_ended = await client.post(
        ended_url,
        headers=tutor.headers,
        json={"periodStart": "2026-12-01", "periodEnd": "2026-12-05"},
    )
    assert res_ended.status_code == 409
    assert res_ended.json()["message"] == "Chỉ tạo báo cáo tiến độ cho lộ trình đang học."

    res_parent = await client.post(
        active_url,
        headers=parent.headers,
        json={"periodStart": "2026-12-01", "periodEnd": "2026-12-05"},
    )
    assert res_parent.status_code == 403

    res_admin_post = await client.post(
        active_url,
        headers=admin.headers,
        json={"periodStart": "2026-12-01", "periodEnd": "2026-12-05"},
    )
    assert res_admin_post.status_code == 403

    res_admin_get = await client.get(active_url, headers=admin.headers)
    assert res_admin_get.status_code == 403

    res_outsider = await client.get(active_url, headers=outsider_tutor.headers)
    assert res_outsider.status_code == 404
    assert res_outsider.json()["message"] == "Không tìm thấy lộ trình."
    assert db_session.scalar(select(ProgressReport.id)) is None


async def test_ac_progress_06_tu_dong_tong_hop_chu_nhat_hang_tuan(  # AC-PROGRESS-06, D15, D35
    db_session: Session, progress_setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    sunday_night = _vn_utc(2026, 12, 6, 20, 30)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: sunday_night)
    parent, _, create_roadmap = progress_setup

    l1, _ = create_roadmap(status="Active", start_date=date(2026, 11, 23))
    l2, _ = create_roadmap(status="Draft", start_date=date(2026, 11, 23))

    service = ProgressReportService(
        ProgressReportRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert service.generate_weekly_reports() == 1
    assert service.generate_weekly_reports() == 0

    reports_l1 = list(
        db_session.scalars(select(ProgressReport).where(ProgressReport.roadmap_id == l1.id))
    )
    assert len(reports_l1) == 1
    assert reports_l1[0].is_auto is True
    assert reports_l1[0].period_start == date(2026, 11, 30)
    assert reports_l1[0].period_end == date(2026, 12, 6)
    assert (
        db_session.scalar(select(ProgressReport.id).where(ProgressReport.roadmap_id == l2.id))
        is None
    )

    notifications = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == parent.user_id,
                Notification.type == NotificationType.PROGRESS,
            )
        )
    )
    assert len(notifications) == 1
    assert notifications[0].link == f"/parent/roadmaps/{l1.id}?tab=progress"

    # Trước 20:00 Chủ nhật (19:30 ngày 13/12/2026) chỉ tổng hợp tuần đã đóng trước đó,
    # không tổng hợp sớm tuần 07/12..13/12.
    monkeypatch.setattr(
        "app.services.progress_reports.utc_now", lambda: _vn_utc(2026, 12, 13, 19, 30)
    )
    assert service.generate_weekly_reports() == 0


async def test_ac_progress_07_canh_bao_lech_tien_do_dung_mot_lan(  # AC-PROGRESS-07, FR-23, D15, D35
    client, db_session: Session, progress_setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = _vn_utc(2026, 12, 5, 10, 0)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: now)
    parent, tutor, create_roadmap = progress_setup

    roadmap, items = create_roadmap(
        status="Active",
        start_date=date(2026, 11, 2),
        plan_weeks=[(1, False), (2, True), (3, False)],
    )

    service = ProgressReportService(
        ProgressReportRepository(db_session),
        NotificationService(NotificationRepository(db_session), LoggingEmailSender()),
    )
    assert service.alert_behind_roadmaps() == 1
    assert service.alert_behind_roadmaps() == 0

    db_session.expire_all()
    refreshed = {
        item.week_number: item
        for item in db_session.scalars(
            select(RoadmapPlanItem).where(RoadmapPlanItem.roadmap_id == roadmap.id)
        )
    }
    assert refreshed[1].behind_alerted_at is not None
    assert refreshed[2].behind_alerted_at is None
    assert refreshed[3].behind_alerted_at is None

    tutor_notis = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == tutor.user_id,
                Notification.type == NotificationType.PROGRESS,
            )
        )
    )
    parent_notis = list(
        db_session.scalars(
            select(Notification).where(
                Notification.recipient_id == parent.user_id,
                Notification.type == NotificationType.PROGRESS,
            )
        )
    )
    assert len(tutor_notis) == 1
    assert len(parent_notis) == 1
    assert tutor_notis[0].link == f"/tutor/roadmaps/{roadmap.id}?tab=progress"
    assert parent_notis[0].link == f"/parent/roadmaps/{roadmap.id}?tab=progress"

    listed = await client.get(
        f"{ROADMAPS}/{roadmap.id}/progress-reports",
        headers=tutor.headers,
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["data"]["scheduleStatus"] == {
        "isBehindSchedule": True,
        "overdueWeeks": [1],
        "lagWeeks": 3,
    }


async def test_schedule_status_lo_trinh_khong_active_luon_khong_tre(  # FR-23
    client, progress_setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = _vn_utc(2026, 12, 5, 10, 0)
    monkeypatch.setattr("app.services.progress_reports.utc_now", lambda: now)
    _, tutor, create_roadmap = progress_setup

    draft_roadmap, _ = create_roadmap(
        status="Draft",
        start_date=date(2026, 11, 2),
        plan_weeks=[(1, False)],
    )
    ended_roadmap, _ = create_roadmap(
        status="Ended",
        start_date=date(2026, 11, 2),
        plan_weeks=[(1, False)],
    )
    for roadmap in (draft_roadmap, ended_roadmap):
        res = await client.get(f"{ROADMAPS}/{roadmap.id}/progress-reports", headers=tutor.headers)
        assert res.status_code == 200, res.text
        assert res.json()["data"]["scheduleStatus"] == {
            "isBehindSchedule": False,
            "overdueWeeks": [],
            "lagWeeks": 0,
        }
