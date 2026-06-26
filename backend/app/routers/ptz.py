import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Camera
from ..onvif_client import ONVIFOperationError, ONVIFPTZClient


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cameras/{camera_id}/ptz", tags=["ptz"])


def _camera_or_404(db: Session, camera_id: int) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camera non trovata")
    if not camera.enabled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Camera disabilitata")
    return camera


@router.post("/move", response_model=schemas.PTZResponse)
def move(camera_id: int, payload: schemas.PTZMoveRequest, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        client.pulse(camera, payload.direction, payload.speed, payload.duration)
        return schemas.PTZResponse(ok=True, message=f"PTZ {payload.direction} inviato")
    except ONVIFOperationError as exc:
        logger.info("PTZ move failed for camera %s: %s", camera.id, exc)
        return schemas.PTZResponse(ok=False, message=str(exc))


@router.post("/stop", response_model=schemas.PTZResponse)
def stop(camera_id: int, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        client.stop(camera)
        return schemas.PTZResponse(ok=True, message="PTZ stop inviato")
    except ONVIFOperationError as exc:
        logger.info("PTZ stop failed for camera %s: %s", camera.id, exc)
        return schemas.PTZResponse(ok=False, message=str(exc))


@router.post("/zoom", response_model=schemas.PTZResponse)
def zoom(camera_id: int, payload: schemas.PTZZoomRequest, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        client.pulse(camera, payload.direction, payload.speed, payload.duration)
        return schemas.PTZResponse(ok=True, message=f"PTZ {payload.direction} inviato")
    except ONVIFOperationError as exc:
        logger.info("PTZ zoom failed for camera %s: %s", camera.id, exc)
        return schemas.PTZResponse(ok=False, message=str(exc))


@router.get("/status", response_model=schemas.PTZResponse)
def status_ptz(camera_id: int, db: Session = Depends(get_db)):
    camera = _camera_or_404(db, camera_id)
    client = ONVIFPTZClient()
    try:
        return schemas.PTZResponse(ok=True, message="Stato PTZ letto", data=client.status(camera))
    except ONVIFOperationError as exc:
        logger.info("PTZ status failed for camera %s: %s", camera.id, exc)
        return schemas.PTZResponse(ok=False, message=str(exc), data=None)
