from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Camera, DashboardSettings
from .cameras import camera_to_read


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _settings(db: Session) -> DashboardSettings:
    settings = db.get(DashboardSettings, 1)
    if settings is None:
        settings = DashboardSettings(id=1)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("")
def get_dashboard(db: Session = Depends(get_db)):
    settings = _settings(db)
    cameras = (
        db.query(Camera)
        .filter(Camera.enabled.is_(True))
        .order_by(Camera.grid_order.asc(), Camera.id.asc())
        .all()
    )
    return {
        "settings": schemas.DashboardSettingsRead(
            default_card_size=settings.default_card_size,
            show_ptz_controls=settings.show_ptz_controls,
        ),
        "cameras": [camera_to_read(camera) for camera in cameras],
    }


@router.get("/settings", response_model=schemas.DashboardSettingsRead)
def get_dashboard_settings(db: Session = Depends(get_db)):
    settings = _settings(db)
    return schemas.DashboardSettingsRead(
        default_card_size=settings.default_card_size,
        show_ptz_controls=settings.show_ptz_controls,
    )


@router.put("/settings", response_model=schemas.DashboardSettingsRead)
def update_dashboard_settings(
    payload: schemas.DashboardSettingsUpdate,
    db: Session = Depends(get_db),
):
    settings = _settings(db)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(settings, key, value)
    db.commit()
    db.refresh(settings)
    return schemas.DashboardSettingsRead(
        default_card_size=settings.default_card_size,
        show_ptz_controls=settings.show_ptz_controls,
    )


@router.put("/cameras/{camera_id}", response_model=schemas.CameraRead)
def update_camera_dashboard(
    camera_id: int,
    payload: schemas.CameraDashboardUpdate,
    db: Session = Depends(get_db),
):
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camera non trovata")

    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(camera, key, value)
    db.commit()
    db.refresh(camera)
    return camera_to_read(camera)
