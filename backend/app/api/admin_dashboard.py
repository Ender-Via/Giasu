from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.constants import ROLE_ADMIN
from app.db.session import get_db
from app.repositories.admin_dashboard import AdminDashboardRepository
from app.schemas.admin_dashboard import AdminDashboardResponse
from app.schemas.auth import CurrentUserResponse
from app.schemas.common import ApiResponse
from app.services.admin_dashboard import AdminDashboardService

router = APIRouter(prefix="/api/admin", tags=["AdminDashboard"])

AdminUser = Annotated[CurrentUserResponse, Depends(require_roles(ROLE_ADMIN))]


def get_admin_dashboard_service(
    db: Annotated[Session, Depends(get_db)],
) -> AdminDashboardService:
    return AdminDashboardService(AdminDashboardRepository(db))


Service = Annotated[AdminDashboardService, Depends(get_admin_dashboard_service)]


@router.get("/dashboard", response_model=ApiResponse[AdminDashboardResponse])
def get_admin_dashboard(
    current_user: AdminUser,
    service: Service,
    fromDate: str | None = None,
    toDate: str | None = None,
) -> ApiResponse[AdminDashboardResponse]:
    del current_user
    return ApiResponse[AdminDashboardResponse].ok(
        service.get_dashboard(from_date_raw=fromDate, to_date_raw=toDate)
    )
