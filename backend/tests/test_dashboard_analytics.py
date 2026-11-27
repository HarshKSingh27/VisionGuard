from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.inspection import Inspection
from app.models.user import User


def _get_test_user(db_session: Session, email: str = "inspector@visionguard.ai") -> User:
    user = db_session.query(User).filter(User.email == email).first()
    assert user is not None
    return user


def _insert_inspection(
    db_session: Session,
    user_id: int,
    status: str,
    total_defects: int,
    created_at: datetime,
) -> Inspection:
    record = Inspection(
        user_id=user_id,
        original_image_path="storage/uploads/test.jpg",
        annotated_image_path="storage/annotated/test.jpg",
        total_defects=total_defects,
        inspection_status=status,
        confidence_threshold=0.25,
        model_version="yolov8n",
        created_at=created_at,
    )
    db_session.add(record)
    db_session.commit()
    db_session.refresh(record)
    return record


def test_analytics_trends_defective_only(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
) -> None:
    user = _get_test_user(db_session)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today_str = now.strftime("%Y-%m-%d")

    _insert_inspection(db_session, user.id, "defective", 5, now)
    _insert_inspection(db_session, user.id, "defective", 3, now)

    summary = client.get("/api/dashboard/summary", headers=auth_headers).json()
    trends = client.get("/api/dashboard/inspection-trends?days=30", headers=auth_headers).json()

    assert summary["total_inspections"] == 2
    assert summary["defective_count"] == 2
    assert summary["clean_count"] == 0
    assert trends == [
        {
            "date": today_str,
            "count": 2,
            "total": 2,
            "defective": 2,
            "clean": 0,
        }
    ]


def test_analytics_trends_clean_only(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
) -> None:
    user = _get_test_user(db_session)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today_str = now.strftime("%Y-%m-%d")

    _insert_inspection(db_session, user.id, "clean", 0, now)
    _insert_inspection(db_session, user.id, "clean", 0, now)

    summary = client.get("/api/dashboard/summary", headers=auth_headers).json()
    trends = client.get("/api/dashboard/inspection-trends?days=30", headers=auth_headers).json()

    assert summary["total_inspections"] == 2
    assert summary["defective_count"] == 0
    assert summary["clean_count"] == 2
    assert trends == [
        {
            "date": today_str,
            "count": 2,
            "total": 2,
            "defective": 0,
            "clean": 2,
        }
    ]


def test_analytics_trends_mixed_and_date_range_filtering(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
) -> None:
    user = _get_test_user(db_session)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    old_dt = now - timedelta(days=15)
    today_str = now.strftime("%Y-%m-%d")
    old_str = old_dt.strftime("%Y-%m-%d")

    _insert_inspection(db_session, user.id, "defective", 2, now)
    _insert_inspection(db_session, user.id, "defective", 1, now)
    _insert_inspection(db_session, user.id, "clean", 0, now)
    _insert_inspection(db_session, user.id, "defective", 4, old_dt)

    summary = client.get("/api/dashboard/summary", headers=auth_headers).json()
    trends_7 = client.get("/api/dashboard/inspection-trends?days=7", headers=auth_headers).json()
    trends_30 = client.get("/api/dashboard/inspection-trends?days=30", headers=auth_headers).json()

    assert summary["total_inspections"] == 4
    assert summary["defective_count"] == 3
    assert summary["clean_count"] == 1

    assert trends_7 == [
        {
            "date": today_str,
            "count": 3,
            "total": 3,
            "defective": 2,
            "clean": 1,
        }
    ]
    assert trends_30 == [
        {
            "date": old_str,
            "count": 1,
            "total": 1,
            "defective": 1,
            "clean": 0,
        },
        {
            "date": today_str,
            "count": 3,
            "total": 3,
            "defective": 2,
            "clean": 1,
        },
    ]
    assert sum(row["total"] for row in trends_30) == summary["total_inspections"]
    assert sum(row["defective"] for row in trends_30) == summary["defective_count"]
    assert sum(row["clean"] for row in trends_30) == summary["clean_count"]
