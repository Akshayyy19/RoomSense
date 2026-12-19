# RoomSense — AI-Powered 3D Room Reconstruction & Interior Design Platform

Browser-based 3D kitchen planning, design validation, AI layout optimization, and photo/video room reconstruction prototype built with **React + Three.js (React Three Fiber / Drei)** and **Python FastAPI + SQLAlchemy + OpenCV + NumPy**.

## Database Architecture

Instead of requiring a separate database server daemon out-of-the-box, RoomSense uses a **normalized SQLAlchemy 2.0 relational schema** backed by **SQLite (`backend/data/roomsense.db`) by default** and fully portable to **PostgreSQL** via `DATABASE_URL`:

| Table | Purpose |
| --- | --- |
| `users` | Homeowner and administrator accounts with bcrypt password hashes & RBAC roles |
| `furniture_catalog` | Kitchen furniture & appliance definitions, resize bounds, front clearances, 3D shape types |
| `projects` | User-owned kitchen design projects (`manual` or `scan` mode) and active version reference |
| `rooms` | Rectangular room dimensions (`length`, `width`, `height`), finishes, and scan calibration metadata |
| `room_openings` | Doors and windows positioned along `north`/`south`/`east`/`west` walls with swing/sill clearances |
| `design_versions` | Saved design snapshots with overall score, component breakdown, warnings, and explanations |
| `design_items` | Placed 3D items per version (`x`, `y`, `z`, `rotation_y`, dimensions, `is_fixed` lock flag) |
| `scan_jobs` | Background photo/video reconstruction progress, detected openings/objects, and point cloud path |
| `scan_media_files` | Uploaded media metadata and extracted keyframe sharpness scores (binaries stored on disk) |

To switch to PostgreSQL, set:
```bash
set DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/roomsense
```

## Implemented Modules

- **Module 1 (Authentication):** JWT registration, login, role-based access (`homeowner`, `admin`), and per-user project isolation.
- **Module 2 (Project Management):** Create, edit, delete projects, save multiple named versions, and compare versions side-by-side.
- **Module 3 (3D Room Editor):** Interactive Three.js / React Three Fiber 3D room with floor drag-and-drop, rotation, resizing, pin/lock, doors & windows, orbit/top/elevation camera views, and grid/clearance overlays.
- **Module 4 (Design Validation):** 3D/2D OBB collision detection, wall bounds checks, door/window obstruction detection, appliance front-clearance, and walkable aisle estimation.
- **Module 5 (AI Design Engine):** Simulated Annealing optimizer maximizing collision safety, opening access, walking clearance, and kitchen work-triangle ergonomics while respecting pinned fixed items.
- **Modules 6–9 (Room Scanning, Analysis, 3D Reconstruction & Calibration Prototype):** OpenCV frame extraction & Laplacian sharpness filtering, opening/object estimation, 3D colored point cloud overlay, and reference-wall scale calibration with independent-wall `Error (%)` verification.

## Running Locally

### 1. Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
```
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Open: `http://localhost:5173`

### Demo Accounts
- **Homeowner:** `homeowner@roomsense.dev` / `roomsense123`
- **Admin:** `admin@roomsense.dev` / `admin1234`

### 3. Run Automated Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
