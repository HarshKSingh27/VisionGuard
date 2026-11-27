from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.inspection import InspectionListResponse, InspectionResponse
from app.services import inspection_service

router = APIRouter(prefix="/api/inspections", tags=["Inspections"])


@router.post(
    "",
    response_model=InspectionResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/",
    response_model=InspectionResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_inspection(
    request: Request,
    file: UploadFile = File(...),
    confidence_threshold: float = Form(settings.MODEL_CONFIDENCE_THRESHOLD),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InspectionResponse:
    """Upload an inspection image, run defect detection, and return results."""
    ml_service = getattr(request.app.state, "ml_service", None)
    inspection = await inspection_service.create_inspection(
        db=db,
        user_id=current_user.id,
        file=file,
        confidence_threshold=confidence_threshold,
        ml_service=ml_service,
    )
    return InspectionResponse.model_validate(inspection)


@router.get("", response_model=InspectionListResponse)
@router.get("/", response_model=InspectionListResponse, include_in_schema=False)
def list_inspections(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    defect_class: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InspectionListResponse:
    """List paginated inspections owned by the authenticated user."""
    items, total = inspection_service.list_inspections(
        db=db,
        user_id=current_user.id,
        page=page,
        per_page=per_page,
        status=status_filter,
        defect_class=defect_class,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    return InspectionListResponse(
        inspections=[InspectionResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{inspection_id}", response_model=InspectionResponse)
def get_inspection(
    inspection_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InspectionResponse:
    """Retrieve a single inspection owned by the authenticated user."""
    inspection = inspection_service.get_inspection(
        db=db,
        inspection_id=inspection_id,
        user_id=current_user.id,
    )
    return InspectionResponse.model_validate(inspection)


@router.delete("/{inspection_id}")
def delete_inspection(
    inspection_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Delete a user-owned inspection and its stored image assets."""
    inspection_service.delete_inspection(
        db=db,
        inspection_id=inspection_id,
        user_id=current_user.id,
    )
    return {
        "message": "Inspection deleted successfully",
        "inspection_id": inspection_id,
    }
