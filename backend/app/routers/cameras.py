import logging
import os
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..go2rtc_config import GO2RTC_CONFIG_PATH, reload_go2rtc, write_config
from ..models import Camera
from ..onvif_client import ONVIFOperationError, ONVIFPTZClient


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cameras", tags=["cameras"])


def _slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9_-]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value[:70] or "camera"


def _unique_stream_name(db: Session, base: str, camera_id: int | None = None) -> str:
    base_slug = _slugify(base)
    candidate = base_slug
    suffix = 2

    while True:
        query = db.query(Camera).filter(Camera.stream_name == candidate)
        if camera_id is not None:
            query = query.filter(Camera.id != camera_id)
        if not query.first():
            return candidate
        candidate = f"{base_slug}-{suffix}"
        suffix += 1


def _camera_or_404(db: Session, camera_id: int) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camera non trovata")
    return camera


def camera_to_read(camera: Camera) -> schemas.CameraRead:
    stream_mode = os.getenv("GO2RTC_STREAM_MODE", "webrtc")
    stream_url = f"/go2rtc/stream.html?src={quote(camera.stream_name)}&mode={quote(stream_mode)}"
    return schemas.CameraRead(
        id=camera.id,
        name=camera.name,
        host=camera.host,
        onvif_port=camera.onvif_port,
        username=camera.username,
        enabled=camera.enabled,
        stream_name=camera.stream_name,
        grid_order=camera.grid_order,
        dashboard_size=camera.dashboard_size,
        password_set=bool(camera.password),
        stream_url=stream_url,
    )


@router.get("", response_model=list[schemas.CameraRead])
def list_cameras(db: Session = Depends(get_db)):
    cameras = db.query(Camera).order_by(Camera.grid_order.asc(), Camera.id.asc()).all()
    return [camera_to_read(camera) for camera in cameras]


@router.post("", response_model=schemas.CameraRead, status_code=status.HTTP_201_CREATED)
def create_camera(payload: schemas.CameraCreate, db: Session = Depends(get_db)):
    next_order = db.query(Camera).count()
    stream_name = _unique_stream_name(db, payload.stream_name or payload.name)
    camera = Camera(
        name=payload.name,
        host=payload.host,
        onvif_port=payload.onvif_port,
        username=payload.username,
        password=payload.password,
        enabled=payload.enabled,
        stream_name=stream_name,
        grid_order=payload.grid_order if payload.grid_order is not None else next_order,
        dashboard_size=payload.dashboard_size,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    write_config(db)
    return camera_to_read(camera)


@router.post("/go2rtc/reload", response_model=schemas.Go2RTCReloadResponse)
def regenerate_go2rtc(db: Session = Depends(get_db)):
    config_path, streams = write_config(db)
    ok, message = reload_go2rtc()
    return schemas.Go2RTCReloadResponse(
        ok=ok,
        message=message,
        config_path=str(config_path),
        streams=streams,
    )


@router.get("/{camera_id}", response_model=schemas.CameraRead)
def get_camera(camera_id: int, db: Session = Depends(get_db)):
    return camera_to_read(_camera_or_404(db, camera_id))


@router.put("/{camera_id}", response_model=schemas.CameraRead)
def update_camera(camera_id: int, payload: schemas.CameraUpdate, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    data = payload.model_dump(exclude_unset=True)

    if "stream_name" in data and data["stream_name"]:
        data["stream_name"] = _unique_stream_name(db, data["stream_name"], camera_id=camera.id)
    elif "stream_name" in data and not data["stream_name"]:
        data.pop("stream_name")

    if "password" in data and data["password"] in (None, ""):
        data.pop("password")

    for key, value in data.items():
        setattr(camera, key, value)

    db.commit()
    db.refresh(camera)
    write_config(db)
    return camera_to_read(camera)


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_camera(camera_id: int, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    db.delete(camera)
    db.commit()
    write_config(db)
    return None


@router.post("/{camera_id}/test", response_model=schemas.ONVIFTestResponse)
def test_camera(camera_id: int, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        result = client.test_connection(camera)
        return schemas.ONVIFTestResponse(**result)
    except ONVIFOperationError as exc:
        return schemas.ONVIFTestResponse(ok=False, message=str(exc), profiles=[])


@router.get("/{camera_id}/media-profiles")
def get_media_profiles(camera_id: int, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        return {"ok": True, "profiles": client.get_profiles(camera)}
    except ONVIFOperationError as exc:
        logger.info("Profiles request failed for camera %s: %s", camera.id, exc)
        return {"ok": False, "message": str(exc), "profiles": []}
