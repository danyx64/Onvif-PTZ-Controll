import hmac
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .database import Base, SessionLocal, engine
from .go2rtc_config import write_config
from .models import Camera, DashboardSettings
from .routers import cameras, dashboard, ptz


load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

security = HTTPBasic(auto_error=False)


def _auth_enabled() -> bool:
    return os.getenv("AUTH_ENABLED", "false").lower() in {"1", "true", "yes", "on"}


def require_auth(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    if not _auth_enabled():
        return "local"

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenziali richieste",
            headers={"WWW-Authenticate": "Basic"},
        )

    expected_username = os.getenv("ADMIN_USERNAME", "admin")
    expected_password = os.getenv("ADMIN_PASSWORD", "password")

    username_ok = hmac.compare_digest(credentials.username, expected_username)
    password_ok = hmac.compare_digest(credentials.password, expected_password)
    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenziali non valide",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def _seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.get(DashboardSettings, 1) is None:
            db.add(DashboardSettings(id=1, default_card_size="medium", show_ptz_controls=True))

        seed_enabled = os.getenv("SEED_EXAMPLE_CAMERAS", "true").lower() in {"1", "true", "yes"}
        if seed_enabled and db.query(Camera).count() == 0:
            db.add_all(
                [
                    Camera(
                        name="Camera 20",
                        host="192.168.1.20",
                        onvif_port=8000,
                        username="admin",
                        password="admin",
                        enabled=True,
                        stream_name="camera-20",
                        grid_order=0,
                        dashboard_size="medium",
                    ),
                    Camera(
                        name="Camera 15",
                        host="192.168.1.15",
                        onvif_port=8000,
                        username="admin",
                        password="admin",
                        enabled=True,
                        stream_name="camera-15",
                        grid_order=1,
                        dashboard_size="medium",
                    ),
                ]
            )
            logger.info("Seed telecamere di esempio creato")

        db.commit()
        write_config(db)
    except Exception:
        db.rollback()
        logger.exception("Errore durante inizializzazione database/config")
        raise
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _seed_database()
    yield


app = FastAPI(
    title="ONVIF PTZ Dashboard",
    description="Dashboard LAN per telecamere ONVIF PTZ con go2rtc/WebRTC",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])
api.include_router(cameras.router)
api.include_router(ptz.router)
api.include_router(dashboard.router)


@api.get("/auth/me")
def auth_me(username: str = Depends(require_auth)):
    return {"username": username, "auth_enabled": _auth_enabled()}


app.include_router(api)


@app.get("/health")
def health():
    return {"ok": True}
