from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth & Users ----------

class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AdminUserUpdateRequest(BaseModel):
    role: Literal["homeowner", "admin"] | None = None
    is_active: bool | None = None


# ---------- Furniture Catalogue ----------

class CatalogItemBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: Literal["appliance", "cabinet", "storage", "dining", "fixture"]
    default_width: float = Field(gt=0.1, le=5.0)
    default_depth: float = Field(gt=0.1, le=5.0)
    default_height: float = Field(gt=0.1, le=3.5)
    min_width: float = Field(gt=0.1, le=5.0)
    max_width: float = Field(gt=0.1, le=6.0)
    min_depth: float = Field(gt=0.1, le=5.0)
    max_depth: float = Field(gt=0.1, le=6.0)
    min_height: float = Field(gt=0.1, le=3.5)
    max_height: float = Field(gt=0.1, le=4.0)
    clearance_front: float = Field(ge=0.0, le=2.5, default=0.75)
    clearance_side: float = Field(ge=0.0, le=1.0, default=0.05)
    wall_mounted: bool = False
    mount_height: float = Field(ge=0.0, le=3.0, default=0.0)
    color_hex: str = Field(default="#64748b", max_length=16)
    shape_type: str = Field(default="box", max_length=50)
    description: str = ""
    is_active: bool = True


class CatalogItemCreate(CatalogItemBase):
    pass


class CatalogItemUpdate(BaseModel):
    name: str | None = None
    category: Literal["appliance", "cabinet", "storage", "dining", "fixture"] | None = None
    default_width: float | None = Field(default=None, gt=0.1, le=5.0)
    default_depth: float | None = Field(default=None, gt=0.1, le=5.0)
    default_height: float | None = Field(default=None, gt=0.1, le=3.5)
    clearance_front: float | None = Field(default=None, ge=0.0, le=2.5)
    wall_mounted: bool | None = None
    mount_height: float | None = Field(default=None, ge=0.0, le=3.0)
    color_hex: str | None = None
    description: str | None = None
    is_active: bool | None = None


class CatalogItemOut(CatalogItemBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Room & Openings ----------

class OpeningIn(BaseModel):
    id: int | None = None
    opening_type: Literal["door", "window"]
    wall: Literal["north", "south", "east", "west"]
    offset_along_wall: float = Field(ge=0.0)
    width: float = Field(gt=0.2, le=4.0)
    height: float = Field(gt=0.2, le=3.2)
    sill_height: float = Field(ge=0.0, le=2.5, default=0.0)
    swing_direction: Literal["inward", "outward", "sliding"] = "inward"
    clearance_depth: float = Field(ge=0.3, le=2.0, default=0.95)
    label: str = ""


class OpeningOut(OpeningIn):
    id: int
    room_id: int

    model_config = {"from_attributes": True}


class RoomUpdateRequest(BaseModel):
    length: float = Field(ge=1.8, le=20.0)
    width: float = Field(ge=1.8, le=20.0)
    height: float = Field(ge=2.0, le=6.0)
    wall_thickness: float = Field(ge=0.05, le=0.5, default=0.15)
    floor_material: str = "light_oak"
    wall_color: str = "#f1f5f9"
    openings: list[OpeningIn] | None = None


class RoomOut(BaseModel):
    id: int
    project_id: int
    length: float
    width: float
    height: float
    wall_thickness: float
    floor_material: str
    wall_color: str
    has_visual_reconstruction: bool
    point_cloud_path: str | None
    calibration_status: str
    calibration_scale_factor: float
    calibration_reference_wall: str | None
    calibration_known_length: float | None
    openings: list[OpeningOut] = []

    model_config = {"from_attributes": True}


# ---------- Design Items & Versions ----------

class DesignItemIn(BaseModel):
    id: int | None = None
    catalog_item_id: int
    label: str = Field(min_length=1, max_length=120)
    x: float
    y: float = 0.0
    z: float
    rotation_y: float = 0.0
    width: float = Field(gt=0.1, le=6.0)
    depth: float = Field(gt=0.1, le=6.0)
    height: float = Field(gt=0.1, le=4.0)
    is_fixed: bool = False
    color_hex: str = "#64748b"


class DesignItemOut(DesignItemIn):
    id: int
    version_id: int

    model_config = {"from_attributes": True}


class DesignWarning(BaseModel):
    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    affected_item_ids: list[int | str] = []
    affected_labels: list[str] = []
    details: dict[str, Any] = {}


class ScoreBreakdown(BaseModel):
    total_score: float
    collision_score: float
    opening_access_score: float
    clearance_score: float
    ergonomics_score: float
    space_efficiency_score: float


class ValidationResponse(BaseModel):
    valid: bool
    layout_score: float
    score_breakdown: ScoreBreakdown
    warnings: list[DesignWarning]


class DesignVersionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    notes: str = ""
    source: Literal["manual", "optimization", "scan_import"] = "manual"
    explanation: str = ""
    items: list[DesignItemIn]


class DesignVersionOut(BaseModel):
    id: int
    project_id: int
    version_number: int
    name: str
    notes: str
    source: str
    layout_score: float
    score_breakdown_json: dict[str, Any]
    warnings_json: list[dict[str, Any]]
    explanation: str
    room_snapshot_json: dict[str, Any]
    created_at: datetime
    items: list[DesignItemOut] = []

    model_config = {"from_attributes": True}


class VersionComparisonOut(BaseModel):
    version_a: DesignVersionOut
    version_b: DesignVersionOut
    score_delta: float
    warning_count_delta: int
    item_count_delta: int
    summary: list[str]


# ---------- Projects ----------

class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    room_type: str = "kitchen"
    creation_mode: Literal["manual", "scan"] = "manual"
    length: float = Field(ge=1.8, le=20.0, default=4.4)
    width: float = Field(ge=1.8, le=20.0, default=3.5)
    height: float = Field(ge=2.0, le=6.0, default=2.8)
    openings: list[OpeningIn] | None = None
    seed_starter_kitchen: bool = True


class ProjectUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    active_version_id: int | None = None


class ProjectSummaryOut(BaseModel):
    id: int
    owner_id: int
    name: str
    description: str
    room_type: str
    creation_mode: str
    active_version_id: int | None
    created_at: datetime
    updated_at: datetime
    latest_score: float | None = None
    version_count: int = 0
    warning_count: int = 0

    model_config = {"from_attributes": True}


class ProjectDetailOut(BaseModel):
    id: int
    owner_id: int
    name: str
    description: str
    room_type: str
    creation_mode: str
    active_version_id: int | None
    created_at: datetime
    updated_at: datetime
    room: RoomOut
    versions: list[DesignVersionOut]
    latest_scan_job: "ScanJobOut | None" = None


# ---------- AI Validation & Optimization ----------

class ValidateLayoutRequest(BaseModel):
    items: list[DesignItemIn]


class OptimizeLayoutRequest(BaseModel):
    items: list[DesignItemIn]
    iterations: int = Field(ge=50, le=2500, default=450)
    num_suggestions: int = Field(ge=1, le=5, default=3)


class OptimizationSuggestion(BaseModel):
    rank: int
    name: str
    layout_score: float
    score_delta: float
    score_breakdown: ScoreBreakdown
    warnings: list[DesignWarning]
    reasons: list[str]
    items: list[DesignItemIn]


class OptimizeLayoutResponse(BaseModel):
    baseline_score: float
    baseline_breakdown: ScoreBreakdown
    baseline_warnings: list[DesignWarning]
    suggestions: list[OptimizationSuggestion]


# ---------- Scanning & Calibration ----------

class ScanMediaOut(BaseModel):
    id: int
    file_type: str
    original_filename: str
    file_size_bytes: int
    sharpness_score: float | None
    url: str

    model_config = {"from_attributes": True}


class ScanJobOut(BaseModel):
    id: int
    project_id: int
    status: str
    progress_pct: int
    status_message: str
    input_type: str
    frames_extracted: int
    frames_kept: int
    estimated_length: float
    estimated_width: float
    estimated_height: float
    detected_openings_json: list[dict[str, Any]]
    detected_objects_json: list[dict[str, Any]]
    point_cloud_url: str | None = None
    preview_frames_json: list[dict[str, Any]]
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class CalibrationRequest(BaseModel):
    reference_wall: Literal["north", "south", "east", "west"]
    known_length_meters: float = Field(gt=0.5, le=20.0)
    actual_height_meters: float | None = Field(default=None, gt=1.8, le=6.0)
    corrected_openings: list[OpeningIn] | None = None
    apply_detected_objects: bool = True
    check_wall_actual_meters: float | None = Field(default=None, gt=0.5, le=20.0)


class CalibrationResponse(BaseModel):
    room: RoomOut
    scale_factor: float
    calibrated_length: float
    calibrated_width: float
    calibrated_height: float
    validation_error_pct: float | None = None
    created_version: DesignVersionOut | None = None
