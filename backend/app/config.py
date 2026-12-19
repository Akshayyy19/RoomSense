from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel
import os


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = BASE_DIR / "storage"

DATA_DIR.mkdir(parents=True, exist_ok=True)
STORAGE_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseModel):
    app_name: str = "RoomSense API"
    app_version: str = "1.0.0"
    database_url: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(DATA_DIR / 'roomsense.db').as_posix()}"
    )
    jwt_secret: str = os.getenv(
        "ROOMSENSE_JWT_SECRET", "roomsense-dev-secret-change-in-production"
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("ROOMSENSE_JWT_EXPIRE_MINUTES", "720"))
    storage_dir: Path = STORAGE_DIR
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]


settings = Settings()
