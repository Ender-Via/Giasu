import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from app.api.learning_ai import get_openrouter
from app.core.config import Settings
from app.db.models import Assessment, ClassSession, LearningRoadmap, Notification, ProgressReport
from app.main import app
from app.services.openrouter import OpenRouter
from tests.test_learning_roadmaps import relation as relation
from tests.test_progress_reports import progress_setup as progress_setup
from tests.test_tutor_recruitment import profile_factory as profile_factory
from tests.test_tutor_recruitment import requests_factory as requests_factory

pytestmark = pytest.mark.anyio
BASE = "/api/learning-roadmaps"
PLAN = f"{BASE}/suggest"
PERIOD = {"periodStart": "2026-11-17", "periodEnd": "2026-11-30"}
NOW = datetime(2026, 12, 1, 3, tzinfo=timezone.utc)
PII = "Nguyễn Thuỳ Chi 0901 234 567 chi@example.org 25 Nguyễn Huệ, phường Bến Nghé"
GOAL = "Đạt 8 điểm Toán cuối học kỳ."


def week(number, content="Ôn tập phương trình bậc hai."):
    return {"weekNumber": number, "plannedContent": content, "plannedSessions": 2}


@pytest.fixture
def provider(monkeypatch, client):
    monkeypatch.setattr("app.services.learning_ai.utc_now", lambda: NOW)
    settings = Settings(_env_file=None, openrouter_api_key=SecretStr("test-only"))
    instance = OpenRouter(settings)
    app.dependency_overrides[get_openrouter] = lambda: instance
    connection = Mock()
    monkeypatch.setattr("app.services.openrouter.HTTPSConnection", connection)
    response = connection.return_value.getresponse.return_value
    response.status = 200

    def respond(data):
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(data)}}]}
        ).encode()

    return connection, respond


def context(connection):
    connection.assert_called_with("openrouter.ai", timeout=15)
    call = connection.return_value.request.call_args
    assert call.args == ("POST", "/api/v1/chat/completions")
    payload = json.loads(call.kwargs["body"])
    assert payload["response_format"]["json_schema"]["strict"] is True
    prompt = payload["messages"][1]["content"]
    for private in ("nguyễn", "thuỳ", "0901", "chi@", "huệ", "bến nghé", "kiểm thử", "địa chỉ"):
        assert private not in prompt.lower()
    return json.loads(prompt)


async def test_plan_and_edit_are_drafts_only(client, db_session, relation, provider):
    connection, respond = provider
    _, tutor, add = relation
    application = add()
    application.request.student.full_name = "Minh Anh"
    application.request.requirements = f"Minh Anh luyện tập hình học. {PII}"
    db_session.commit()
    body = {"applicationId": str(application.id), "weeks": 2, "notes": f"Ôn giữa kỳ. {PII}"}
    plan = {"goal": GOAL, "planItems": [week(1), week(2)]}
    respond(plan)
    response = await client.post(PLAN, headers=tutor.headers, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["data"] == plan
    data = context(connection)
    assert data["grade"] == 11 and data["sessionsPerWeek"] == 2
    assert data["subject"] and data["educationLevel"] == "UpperSecondary"
    assert "hình học" in data["requirements"] and "giữa kỳ" in data["notes"]
    assert "minh anh" not in str(data)
    assert str(application.id) not in str(data)
    plan["planItems"][0] = week(1, f"Luyện tập bất đẳng thức. {PII}")
    edited = week(2, "Ôn nhẹ hình học.")
    respond({"goal": "", "planItems": [edited]})
    result = await client.post(
        PLAN,
        headers=tutor.headers,
        json={
            **body,
            "draft": plan,
            "instruction": f"Giảm tải tuần 2. {PII}",
        },
    )
    assert result.status_code == 200, result.text
    assert result.json()["data"] == {"goal": GOAL, "planItems": [plan["planItems"][0], edited]}
    data = context(connection)
    assert "giảm tải tuần 2" in data["instruction"]
    assert "bất đẳng thức" in data["draft"]["planItems"][0]["plannedContent"]
    assert db_session.scalar(select(func.count(LearningRoadmap.id))) == 0


async def test_ai_scope_and_validation(client, relation, other_tutor, provider):
    connection, _ = provider
    parent, tutor, add = relation
    body = {"applicationId": str(add().id), "weeks": 2}
    assert (await client.post(PLAN, json=body)).status_code == 401
    for user, expected in [(parent, 403), (other_tutor, 404)]:
        assert (await client.post(PLAN, headers=user.headers, json=body)).status_code == expected
    for change in ({"weeks": 53}, {"weeks": 0}, {"notes": "x" * 1001}, {"feePerSession": 1}):
        response = await client.post(PLAN, headers=tutor.headers, json=body | change)
        assert response.status_code == 400
    body["applicationId"] = str(add("Pending").id)
    assert (await client.post(PLAN, headers=tutor.headers, json=body)).status_code == 409
    connection.assert_not_called()


async def test_ai_empty_period_and_access(client, progress_setup, other_tutor, provider):
    connection, _ = provider
    parent, tutor, create = progress_setup
    roadmap, _ = create()
    url = f"{BASE}/{roadmap.id}/progress-reports/suggest-comment"
    for user, expected in [(parent, 403), (other_tutor, 404), (tutor, 400)]:
        response = await client.post(url, headers=user.headers, json=PERIOD)
        assert response.status_code == expected
    assert "chưa có" in response.json()["message"]
    for change in (
        {"periodStart": "2026-10-01"},
        {"periodEnd": "2026-12-02"},
        {"periodEnd": "2026-11-16"},
    ):
        response = await client.post(url, headers=tutor.headers, json=PERIOD | change)
        assert response.status_code == 400
    body = {"applicationId": str(roadmap.application_id), "weeks": 2}
    assert (await client.post(PLAN, headers=tutor.headers, json=body)).status_code == 409
    ended, _ = create(status="Ended")
    url = f"{BASE}/{ended.id}/progress-reports/suggest-comment"
    assert (await client.post(url, headers=tutor.headers, json=PERIOD)).status_code == 409
    connection.assert_not_called()


async def test_ai_comment_period_and_no_publish(client, progress_setup, db_session, provider):
    connection, respond = provider
    _, tutor, create = progress_setup
    roadmap, _ = create()
    url = f"{BASE}/{roadmap.id}/progress-reports/suggest-comment"
    comment = {"tutorComment": "Học sinh nắm chắc nội dung đại số."}
    respond(comment)
    db_session.add(
        Assessment(
            roadmap_id=roadmap.id,
            title=f"Kiểm tra đại số {PII}",
            test_date=date(2026, 11, 17),
            score=Decimal("8.5"),
            target_score=Decimal("9"),
            note=PII,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    db_session.commit()
    assert (await client.post(url, headers=tutor.headers, json=PERIOD)).status_code == 200
    assert context(connection)["completed"] == 0
    for hour, status in [(14, "Disputed"), (16, "Completed"), (17, "Completed")]:
        start = datetime(2026, 11, 30, hour, tzinfo=timezone.utc)
        db_session.add(
            ClassSession(
                id=uuid4(),
                roadmap_id=roadmap.id,
                status=status,
                scheduled_start_at=start,
                scheduled_end_at=start + timedelta(minutes=40),
                taught_content=f"Ôn tập đại số {PII}",
                understanding_level=4,
                recorded_at=start,
                homework=f"Bài 3 {PII}",
                tutor_note=f"Tiến bộ {PII}",
                created_at=NOW,
                updated_at=NOW,
            )
        )
    db_session.commit()
    response = await client.post(url, headers=tutor.headers, json=PERIOD)
    assert response.json()["data"] == comment
    evidence = context(connection)
    assert evidence["completed"] == 1 and evidence["averageUnderstanding"] == 4
    assert evidence["averageScore"] == 8.5 and evidence["latestAssessments"][0]["target"] == 9
    session = evidence["latestSessions"][0]
    assert "đại số" in session["content"] and "bài 3" in session["homework"]
    assert "tiến bộ" in session["note"] and not evidence["schedule"]["isBehindSchedule"]
    assert db_session.scalar(select(func.count(ProgressReport.id))) == 0
    assert db_session.scalar(select(func.count(Notification.id))) == 0


async def test_ai_handles_bad_output_timeout_and_rate_limit(client, relation, provider):
    connection, respond = provider
    _, tutor, add = relation
    body = {"applicationId": str(add().id), "weeks": 2}
    for output in (
        {"goal": GOAL, "planItems": [week(1), week(1)]},
        {"goal": GOAL, "planItems": [week(1), week(2)], "feePerSession": 1000},
        {"goal": GOAL, "planItems": [week(1, "x" * 1001), week(2)]},
        {"goal": "ngắn", "planItems": [week(1), week(2)]},
    ):
        respond(output)
        result = await client.post(PLAN, headers=tutor.headers, json=body)
        assert result.status_code == 503 and "nhập tay" in result.text
    connection.return_value.request.side_effect = TimeoutError("sensitive error")
    result = await client.post(PLAN, headers=tutor.headers, json=body)
    assert result.status_code == 503 and "sensitive error" not in result.text
    assert (await client.post(PLAN, headers=tutor.headers, json=body)).status_code == 429
    assert connection.call_count == 5


async def test_ai_missing_api_key(client, relation, provider):
    connection, _ = provider
    _, tutor, add = relation
    app.dependency_overrides[get_openrouter] = lambda: OpenRouter(
        Settings(_env_file=None, openrouter_api_key=None)
    )
    body = {"applicationId": str(add().id), "weeks": 2}
    response = await client.post(PLAN, headers=tutor.headers, json=body)
    assert response.status_code == 503 and "nhập tay" in response.text
    connection.assert_not_called()
