from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_admin
from ..database import get_db
from ..models import FurnitureCatalogItem, User
from ..schemas import CatalogItemCreate, CatalogItemOut, CatalogItemUpdate


router = APIRouter(prefix="/api/catalog", tags=["Furniture Catalog"])


@router.get("", response_model=list[CatalogItemOut])
def list_catalog(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(FurnitureCatalogItem).order_by(
        FurnitureCatalogItem.category.asc(), FurnitureCatalogItem.name.asc()
    )
    if not (include_inactive and current_user.role == "admin"):
        stmt = stmt.where(FurnitureCatalogItem.is_active.is_(True))
    return list(db.scalars(stmt).all())


@router.post("", response_model=CatalogItemOut, status_code=status.HTTP_201_CREATED)
def create_catalog_item(
    payload: CatalogItemCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    existing = db.scalar(
        select(FurnitureCatalogItem).where(FurnitureCatalogItem.name == payload.name.strip())
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A catalog item with this name already exists.",
        )
    item = FurnitureCatalogItem(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{item_id}", response_model=CatalogItemOut)
def update_catalog_item(
    item_id: int,
    payload: CatalogItemUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    item = db.get(FurnitureCatalogItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Catalog item not found.")

    for key, val in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, val)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_catalog_item(
    item_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    item = db.get(FurnitureCatalogItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Catalog item not found.")
    item.is_active = False
    db.commit()
    return None
