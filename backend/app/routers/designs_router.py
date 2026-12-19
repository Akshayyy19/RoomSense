from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User
from ..schemas import (
    OptimizeLayoutRequest,
    OptimizeLayoutResponse,
    ValidateLayoutRequest,
    ValidationResponse,
)
from ..services.optimizer import generate_layout_suggestions
from ..services.validator import validate_and_score_layout
from .projects_router import (
    _catalog_dict,
    _openings_list,
    _room_dict,
    get_owned_project,
)


router = APIRouter(prefix="/api/projects/{project_id}", tags=["Design Validation & AI"])


@router.post("/validate", response_model=ValidationResponse)
def validate_design(
    project_id: int,
    payload: ValidateLayoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    cat_map = _catalog_dict(db)
    items_dicts = [it.model_dump() for it in payload.items]
    return validate_and_score_layout(
        _room_dict(project.room),
        _openings_list(project.room),
        items_dicts,
        cat_map,
    )


@router.post("/optimize", response_model=OptimizeLayoutResponse)
def optimize_design(
    project_id: int,
    payload: OptimizeLayoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    cat_map = _catalog_dict(db)
    items_dicts = [it.model_dump() for it in payload.items]
    return generate_layout_suggestions(
        _room_dict(project.room),
        _openings_list(project.room),
        items_dicts,
        cat_map,
        iterations=payload.iterations,
        num_suggestions=payload.num_suggestions,
    )
