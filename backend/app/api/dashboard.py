from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.dashboard import (
    ConfidenceSummary,
    DashboardSummary,
    DefectDistribution,
    InspectionTrend,
)
from app.schemas.inspection import InspectionResponse
from app.services import inspection_service

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardSummary:
    """Return high-level inspection KPI counters for the authenticated user."""
    return inspection_service.get_dashboard_summary(db=db, user_id=current_user.id)


@router.get("/defect-distribution", response_model=list[DefectDistribution])
def get_defect_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DefectDistribution]:
    """Return defect counts grouped by defect class for the authenticated user."""
    return inspection_service.get_defect_distribution(
        db=db, user_id=current_user.id
    )


@router.get("/inspection-trends", response_model=list[InspectionTrend])
def get_inspection_trends(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InspectionTrend]:
    """Return daily inspection volume trends for the authenticated user."""
    return inspection_service.get_inspection_trends(
        db=db, user_id=current_user.id, days=days
    )


@router.get("/recent", response_model=list[InspectionResponse])
def get_recent_inspections(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InspectionResponse]:
    """Return the most recent inspections for the authenticated user."""
    inspections = inspection_service.get_recent_inspections(
        db=db, user_id=current_user.id, limit=limit
    )
    return [InspectionResponse.model_validate(item) for item in inspections]


@router.get("/confidence-summary", response_model=ConfidenceSummary)
def get_confidence_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConfidenceSummary:
    """Return average, minimum, and maximum detection confidence metrics."""
    return inspection_service.get_confidence_summary(
        db=db, user_id=current_user.id
    )
