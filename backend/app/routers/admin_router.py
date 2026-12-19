from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..database import get_db
from ..models import DesignVersion, FurnitureCatalogItem, Project, ScanJob, User
from ..schemas import AdminUserUpdateRequest, UserOut


router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return list(db.scalars(select(User).order_by(User.id.asc())).all())


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own admin account.")

    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return user


@router.get("/stats")
def get_admin_stats(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return {
        "total_users": db.scalar(select(func.count(User.id))) or 0,
        "total_projects": db.scalar(select(func.count(Project.id))) or 0,
        "total_versions": db.scalar(select(func.count(DesignVersion.id))) or 0,
        "total_scans": db.scalar(select(func.count(ScanJob.id))) or 0,
        "active_catalog_items": db.scalar(
            select(func.count(FurnitureCatalogItem.id)).where(
                FurnitureCatalogItem.is_active.is_(True)
            )
        )
        or 0,
    }
