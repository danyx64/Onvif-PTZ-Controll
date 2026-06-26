import logging
import os
from pathlib import Path
from urllib.parse import quote

import requests
import yaml
from sqlalchemy.orm import Session

from .models import Camera


logger = logging.getLogger(__name__)

GO2RTC_CONFIG_DIR = Path(os.getenv("GO2RTC_CONFIG_DIR", "/config"))
GO2RTC_CONFIG_PATH = GO2RTC_CONFIG_DIR / "go2rtc.yaml"
GO2RTC_API_URL = os.getenv("GO2RTC_API_URL", "http://go2rtc:1984").rstrip("/")


def _onvif_url(camera: Camera) -> str:
    host = f"{camera.host}:{camera.onvif_port}"
    if camera.username:
        username = quote(camera.username, safe="")
        password = quote(camera.password or "", safe="")
        return f"onvif://{username}:{password}@{host}"
    return f"onvif://{host}"


def build_config(db: Session) -> dict:
    cameras = (
        db.query(Camera)
        .filter(Camera.enabled.is_(True))
        .order_by(Camera.grid_order.asc(), Camera.id.asc())
        .all()
    )
    streams = {camera.stream_name: _onvif_url(camera) for camera in cameras if camera.stream_name}

    return {
        "api": {"listen": ":1984"},
        "rtsp": {"listen": ":8554"},
        "webrtc": {"listen": ":8555"},
        "streams": streams,
    }


def write_config(db: Session) -> tuple[Path, list[str]]:
    config = build_config(db)
    GO2RTC_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    GO2RTC_CONFIG_PATH.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    streams = sorted(config.get("streams", {}).keys())
    logger.info("go2rtc config written to %s with %s streams", GO2RTC_CONFIG_PATH, len(streams))
    return GO2RTC_CONFIG_PATH, streams


def reload_go2rtc() -> tuple[bool, str]:
    attempts = [
        ("POST", "/api/restart"),
        ("GET", "/api/restart"),
        ("POST", "/api/config/reload"),
    ]

    errors: list[str] = []
    for method, path in attempts:
        url = f"{GO2RTC_API_URL}{path}"
        try:
            response = requests.request(method, url, timeout=5)
            if response.status_code < 400:
                return True, f"go2rtc reload richiesto con {method} {path}"
            errors.append(f"{method} {path}: HTTP {response.status_code}")
        except requests.RequestException as exc:
            errors.append(f"{method} {path}: {exc.__class__.__name__}")

    message = "Config generata, ma reload go2rtc non confermato. Riavvia go2rtc se necessario."
    if errors:
        message = f"{message} Tentativi: {'; '.join(errors)}"
    logger.warning(message)
    return False, message
