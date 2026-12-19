import io
import os
from pathlib import Path
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_roomsense.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    # Reload config & database cleanly for isolated test DB
    from app import config, database

    config.settings.database_url = f"sqlite:///{db_file.as_posix()}"
    config.settings.storage_dir = storage_dir

    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker

    test_engine = create_engine(
        config.settings.database_url,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _pragma(dbapi_connection, _):
        c = dbapi_connection.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.close()

    database.engine = test_engine
    database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    from app import main as app_main

    app_main.engine = test_engine
    app_main.SessionLocal = database.SessionLocal

    with TestClient(app_main.app) as c:
        yield c


def _auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_seeded_accounts(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    # Homeowner login & starter project exists
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    projs = client.get("/api/projects", headers=h_headers)
    assert projs.status_code == 200
    assert len(projs.json()) == 1
    assert projs.json()[0]["name"] == "Sample Modern Kitchen"


def test_registration_and_project_isolation(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "password123"},
    )
    assert reg.status_code == 201
    alice_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Alice should not see demo homeowner's project
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    demo_proj_id = client.get("/api/projects", headers=h_headers).json()[0]["id"]

    forbidden = client.get(f"/api/projects/{demo_proj_id}", headers=alice_headers)
    assert forbidden.status_code == 403


def test_admin_catalog_and_user_management(client: TestClient):
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    a_headers = _auth_headers(client, "admin@roomsense.dev", "admin1234")

    # Homeowner cannot create catalog items
    denied = client.post(
        "/api/catalog",
        headers=h_headers,
        json={
            "name": "Wine Cooler",
            "category": "appliance",
            "default_width": 0.6,
            "default_depth": 0.6,
            "default_height": 0.85,
            "min_width": 0.4,
            "max_width": 0.9,
            "min_depth": 0.4,
            "max_depth": 0.8,
            "min_height": 0.7,
            "max_height": 1.2,
        },
    )
    assert denied.status_code == 403

    # Admin can create catalog item and view stats
    created = client.post(
        "/api/catalog",
        headers=a_headers,
        json={
            "name": "Dishwasher",
            "category": "appliance",
            "default_width": 0.6,
            "default_depth": 0.6,
            "default_height": 0.85,
            "min_width": 0.55,
            "max_width": 0.65,
            "min_depth": 0.55,
            "max_depth": 0.65,
            "min_height": 0.80,
            "max_height": 0.90,
            "clearance_front": 0.90,
            "shape_type": "cabinet",
        },
    )
    assert created.status_code == 201
    stats = client.get("/api/admin/stats", headers=a_headers)
    assert stats.status_code == 200
    assert stats.json()["active_catalog_items"] >= 10


def test_validation_collision_and_door_obstruction(client: TestClient):
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    proj_id = client.get("/api/projects", headers=h_headers).json()[0]["id"]
    detail = client.get(f"/api/projects/{proj_id}", headers=h_headers).json()
    catalog = client.get("/api/catalog", headers=h_headers).json()
    fridge = next(c for c in catalog if c["shape_type"] == "fridge")
    stove = next(c for c in catalog if c["shape_type"] == "stove")

    # Place fridge directly blocking the south entrance door (south wall z=+1.8, offset 0.45..1.35 -> x in [-1.85, -0.95])
    # And stove overlapping the fridge!
    bad_items = [
        {
            "catalog_item_id": fridge["id"],
            "label": "Blocking Fridge",
            "x": -1.40,
            "y": 0.0,
            "z": 1.35,
            "rotation_y": 3.14159,
            "width": fridge["default_width"],
            "depth": fridge["default_depth"],
            "height": fridge["default_height"],
            "is_fixed": False,
            "color_hex": fridge["color_hex"],
        },
        {
            "catalog_item_id": stove["id"],
            "label": "Overlapping Stove",
            "x": -1.35,
            "y": 0.0,
            "z": 1.30,
            "rotation_y": 3.14159,
            "width": stove["default_width"],
            "depth": stove["default_depth"],
            "height": stove["default_height"],
            "is_fixed": False,
            "color_hex": stove["color_hex"],
        },
    ]

    val = client.post(
        f"/api/projects/{proj_id}/validate",
        headers=h_headers,
        json={"items": bad_items},
    )
    assert val.status_code == 200
    body = val.json()
    assert body["valid"] is False
    codes = {w["code"] for w in body["warnings"]}
    assert "FURNITURE_COLLISION" in codes
    assert "DOOR_BLOCKED" in codes


def test_ai_optimizer_respects_fixed_items_and_improves_score(client: TestClient):
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    proj_id = client.get("/api/projects", headers=h_headers).json()[0]["id"]
    catalog = client.get("/api/catalog", headers=h_headers).json()
    sink = next(c for c in catalog if c["shape_type"] == "sink")
    fridge = next(c for c in catalog if c["shape_type"] == "fridge")
    stove = next(c for c in catalog if c["shape_type"] == "stove")

    # Sink is fixed at (0.0, -1.46); fridge and stove overlap near the door
    items = [
        {
            "catalog_item_id": sink["id"],
            "label": "Pinned Sink",
            "x": 0.0,
            "y": 0.0,
            "z": -1.46,
            "rotation_y": 0.0,
            "width": sink["default_width"],
            "depth": sink["default_depth"],
            "height": sink["default_height"],
            "is_fixed": True,
            "color_hex": sink["color_hex"],
        },
        {
            "catalog_item_id": fridge["id"],
            "label": "Refrigerator",
            "x": -1.40,
            "y": 0.0,
            "z": 1.35,
            "rotation_y": 3.14159,
            "width": fridge["default_width"],
            "depth": fridge["default_depth"],
            "height": fridge["default_height"],
            "is_fixed": False,
            "color_hex": fridge["color_hex"],
        },
        {
            "catalog_item_id": stove["id"],
            "label": "Stove",
            "x": -1.35,
            "y": 0.0,
            "z": 1.30,
            "rotation_y": 3.14159,
            "width": stove["default_width"],
            "depth": stove["default_depth"],
            "height": stove["default_height"],
            "is_fixed": False,
            "color_hex": stove["color_hex"],
        },
    ]

    opt = client.post(
        f"/api/projects/{proj_id}/optimize",
        headers=h_headers,
        json={"items": items, "iterations": 350, "num_suggestions": 2},
    )
    assert opt.status_code == 200
    data = opt.json()
    best = data["suggestions"][0]
    assert best["layout_score"] > data["baseline_score"]
    # Verify pinned sink stayed exactly where it was
    best_sink = next(i for i in best["items"] if i["label"] == "Pinned Sink")
    assert best_sink["x"] == pytest.approx(0.0, abs=1e-4)
    assert best_sink["z"] == pytest.approx(-1.46, abs=1e-4)


def test_version_save_and_compare(client: TestClient):
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    proj_id = client.get("/api/projects", headers=h_headers).json()[0]["id"]
    detail = client.get(f"/api/projects/{proj_id}", headers=h_headers).json()
    v1 = detail["versions"][0]

    # Save v2 with fewer items
    v2_res = client.post(
        f"/api/projects/{proj_id}/versions",
        headers=h_headers,
        json={
            "name": "Minimalist Variant",
            "notes": "Removed breakfast table",
            "source": "manual",
            "items": v1["items"][:3],
        },
    )
    assert v2_res.status_code == 201
    v2 = v2_res.json()

    cmp_res = client.get(
        f"/api/projects/{proj_id}/versions/compare",
        headers=h_headers,
        params={"version_a_id": v1["id"], "version_b_id": v2["id"]},
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["item_count_delta"] == len(v2["items"]) - len(v1["items"])


def test_scan_upload_reconstruction_and_calibration(client: TestClient):
    h_headers = _auth_headers(client, "homeowner@roomsense.dev", "roomsense123")
    proj = client.post(
        "/api/projects",
        headers=h_headers,
        json={
            "name": "Scanned Kitchen Test",
            "creation_mode": "scan",
            "length": 4.0,
            "width": 3.2,
            "height": 2.7,
        },
    ).json()
    proj_id = proj["id"]

    # Create two synthetic room-like textured JPEG images
    files = []
    for idx in range(2):
        img = np.full((240, 320, 3), 205, dtype=np.uint8)
        cv2.rectangle(img, (30 + idx * 15, 40), (140 + idx * 15, 200), (90, 120, 160), 3)
        cv2.rectangle(img, (180 - idx * 10, 50), (280 - idx * 10, 150), (245, 245, 250), -1)
        ok, buf = cv2.imencode(".jpg", img)
        assert ok
        files.append(("files", (f"room_{idx}.jpg", io.BytesIO(buf.tobytes()), "image/jpeg")))

    up = client.post(f"/api/projects/{proj_id}/scan/upload", headers=h_headers, files=files)
    assert up.status_code == 202
    job_id = up.json()["id"]

    # TestClient executes FastAPI BackgroundTasks synchronously before returning
    job = client.get(f"/api/projects/{proj_id}/scan/{job_id}", headers=h_headers).json()
    assert job["status"] == "awaiting_calibration"
    assert job["frames_kept"] >= 1
    assert job["point_cloud_url"] is not None

    pc_res = client.get(job["point_cloud_url"], headers=h_headers)
    assert pc_res.status_code == 200
    assert len(pc_res.json()["points"]) > 100

    # Calibrate against known north wall length = 4.80 m and check independent wall error %
    cal = client.post(
        f"/api/projects/{proj_id}/scan/{job_id}/calibrate",
        headers=h_headers,
        json={
            "reference_wall": "north",
            "known_length_meters": 4.80,
            "apply_detected_objects": True,
            "check_wall_actual_meters": 3.70,
        },
    )
    assert cal.status_code == 200
    cal_data = cal.json()
    assert cal_data["calibrated_length"] == pytest.approx(4.80, abs=0.02)
    assert cal_data["room"]["calibration_status"] == "calibrated"
    assert cal_data["validation_error_pct"] is not None
    assert cal_data["created_version"] is not None
