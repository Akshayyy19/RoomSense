from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="homeowner", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    projects: Mapped[list["Project"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class FurnitureCatalogItem(Base):
    __tablename__ = "furniture_catalog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    default_width: Mapped[float] = mapped_column(Float, nullable=False)
    default_depth: Mapped[float] = mapped_column(Float, nullable=False)
    default_height: Mapped[float] = mapped_column(Float, nullable=False)
    min_width: Mapped[float] = mapped_column(Float, nullable=False)
    max_width: Mapped[float] = mapped_column(Float, nullable=False)
    min_depth: Mapped[float] = mapped_column(Float, nullable=False)
    max_depth: Mapped[float] = mapped_column(Float, nullable=False)
    min_height: Mapped[float] = mapped_column(Float, nullable=False)
    max_height: Mapped[float] = mapped_column(Float, nullable=False)
    clearance_front: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    clearance_side: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    wall_mounted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mount_height: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    color_hex: Mapped[str] = mapped_column(String(16), default="#64748b", nullable=False)
    shape_type: Mapped[str] = mapped_column(String(50), default="box", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    room_type: Mapped[str] = mapped_column(String(40), default="kitchen", nullable=False)
    creation_mode: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    active_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    owner: Mapped["User"] = relationship(back_populates="projects")
    room: Mapped["Room | None"] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    versions: Mapped[list["DesignVersion"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="DesignVersion.version_number.desc()",
    )
    scan_jobs: Mapped[list["ScanJob"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ScanJob.created_at.desc()",
    )


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    length: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)  # X axis (m)
    width: Mapped[float] = mapped_column(Float, default=3.6, nullable=False)   # Z axis (m)
    height: Mapped[float] = mapped_column(Float, default=2.8, nullable=False)  # Y axis (m)
    wall_thickness: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    floor_material: Mapped[str] = mapped_column(String(40), default="light_oak", nullable=False)
    wall_color: Mapped[str] = mapped_column(String(16), default="#f1f5f9", nullable=False)
    has_visual_reconstruction: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    point_cloud_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    calibration_status: Mapped[str] = mapped_column(
        String(32), default="not_required", nullable=False
    )
    calibration_scale_factor: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    calibration_reference_wall: Mapped[str | None] = mapped_column(String(24), nullable=True)
    calibration_known_length: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    project: Mapped["Project"] = relationship(back_populates="room")
    openings: Mapped[list["RoomOpening"]] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )


class RoomOpening(Base):
    __tablename__ = "room_openings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), index=True, nullable=False
    )
    opening_type: Mapped[str] = mapped_column(String(20), nullable=False)  # door | window
    wall: Mapped[str] = mapped_column(String(16), nullable=False)          # north | south | east | west
    offset_along_wall: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[float] = mapped_column(Float, nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)
    sill_height: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    swing_direction: Mapped[str] = mapped_column(String(20), default="inward", nullable=False)
    clearance_depth: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)
    label: Mapped[str] = mapped_column(String(80), default="", nullable=False)

    room: Mapped["Room"] = relationship(back_populates="openings")


class DesignVersion(Base):
    __tablename__ = "design_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_project_version_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    layout_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    score_breakdown_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    warnings_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    room_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="versions")
    items: Mapped[list["DesignItem"]] = relationship(
        back_populates="version", cascade="all, delete-orphan"
    )


class DesignItem(Base):
    __tablename__ = "design_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_id: Mapped[int] = mapped_column(
        ForeignKey("design_versions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    catalog_item_id: Mapped[int] = mapped_column(
        ForeignKey("furniture_catalog.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    x: Mapped[float] = mapped_column(Float, nullable=False)
    y: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    z: Mapped[float] = mapped_column(Float, nullable=False)
    rotation_y: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # radians
    width: Mapped[float] = mapped_column(Float, nullable=False)
    depth: Mapped[float] = mapped_column(Float, nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    color_hex: Mapped[str] = mapped_column(String(16), default="#64748b", nullable=False)

    version: Mapped["DesignVersion"] = relationship(back_populates="items")
    catalog_item: Mapped["FurnitureCatalogItem"] = relationship()


class ScanJob(Base):
    __tablename__ = "scan_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(40), default="queued", nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status_message: Mapped[str] = mapped_column(String(255), default="Queued", nullable=False)
    input_type: Mapped[str] = mapped_column(String(20), default="images", nullable=False)
    frames_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    frames_kept: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_length: Mapped[float] = mapped_column(Float, default=4.4, nullable=False)
    estimated_width: Mapped[float] = mapped_column(Float, default=3.5, nullable=False)
    estimated_height: Mapped[float] = mapped_column(Float, default=2.7, nullable=False)
    detected_openings_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    detected_objects_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    point_cloud_json_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    preview_frames_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    project: Mapped["Project"] = relationship(back_populates="scan_jobs")
    media_files: Mapped[list["ScanMediaFile"]] = relationship(
        back_populates="scan_job", cascade="all, delete-orphan"
    )


class ScanMediaFile(Base):
    __tablename__ = "scan_media_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scan_job_id: Mapped[int] = mapped_column(
        ForeignKey("scan_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    file_type: Mapped[str] = mapped_column(String(24), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sharpness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    scan_job: Mapped["ScanJob"] = relationship(back_populates="media_files")
