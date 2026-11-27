from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services import inspection_service, report_service

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/{inspection_id}/report")
def download_inspection_report(
    inspection_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Generate and stream a PDF inspection report for a user-owned inspection."""
    inspection = inspection_service.get_inspection(
        db=db,
        inspection_id=inspection_id,
        user_id=current_user.id,
    )
    pdf_buffer = report_service.generate_pdf_report(inspection)
    filename = f"visionguard_report_{inspection_id}.pdf"
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
