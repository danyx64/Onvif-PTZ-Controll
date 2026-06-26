import logging
import threading
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import requests
from onvif import ONVIFCamera
from zeep.helpers import serialize_object
from zeep.transports import Transport

from .models import Camera


logger = logging.getLogger(__name__)
CACHE_TTL_SECONDS = 300


class ONVIFOperationError(RuntimeError):
    pass


@dataclass
class _PTZServiceCache:
    media: Any
    ptz: Any
    token: str
    created_at: float


_SERVICE_CACHE: dict[tuple[Any, ...], _PTZServiceCache] = {}
_SERVICE_CACHE_LOCK = threading.Lock()
_COMMAND_LOCKS: dict[tuple[Any, ...], threading.Lock] = {}
_COMMAND_LOCKS_LOCK = threading.Lock()


def _get_value(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _clamp_speed(speed: float) -> float:
    return max(0.01, min(float(speed), 1.0))


def _clamp_duration(duration: float) -> float:
    return max(0.05, min(float(duration), 1.0))


def _duration_value(duration: float) -> timedelta:
    return timedelta(milliseconds=max(50, int(_clamp_duration(duration) * 1000)))


def _camera_label(camera: Camera) -> str:
    return f"{camera.name} ({camera.host}:{camera.onvif_port})"


class ONVIFPTZClient:
    def __init__(self, timeout: int = 4):
        self.timeout = timeout

    def _cache_key(self, camera: Camera) -> tuple[Any, ...]:
        return (
            camera.id,
            camera.host,
            camera.onvif_port,
            camera.username or "",
            camera.password or "",
        )

    def _command_lock_key(self, camera: Camera) -> tuple[Any, ...]:
        return (camera.id, camera.host, camera.onvif_port)

    def _command_lock(self, camera: Camera) -> threading.Lock:
        key = self._command_lock_key(camera)
        with _COMMAND_LOCKS_LOCK:
            lock = _COMMAND_LOCKS.get(key)
            if lock is None:
                lock = threading.Lock()
                _COMMAND_LOCKS[key] = lock
            return lock

    def _connect(self, camera: Camera) -> ONVIFCamera:
        try:
            session = requests.Session()
            transport = Transport(
                session=session,
                timeout=self.timeout,
                operation_timeout=self.timeout,
            )
            return ONVIFCamera(
                camera.host,
                camera.onvif_port,
                camera.username or "",
                camera.password or "",
                no_cache=True,
                transport=transport,
            )
        except Exception as exc:
            logger.warning("ONVIF connection failed for %s: %s", _camera_label(camera), exc)
            raise ONVIFOperationError(f"Connessione ONVIF fallita per {camera.name}") from exc

    def _services(self, camera: Camera):
        device = self._connect(camera)
        try:
            media = device.create_media_service()
            ptz = device.create_ptz_service()
        except Exception as exc:
            logger.warning("ONVIF service discovery failed for %s: %s", _camera_label(camera), exc)
            raise ONVIFOperationError(f"Servizi ONVIF non disponibili per {camera.name}") from exc
        return media, ptz

    def _services_with_token(self, camera: Camera):
        key = self._cache_key(camera)
        now = time.monotonic()

        with _SERVICE_CACHE_LOCK:
            cached = _SERVICE_CACHE.get(key)
            if cached and now - cached.created_at <= CACHE_TTL_SECONDS:
                return cached.media, cached.ptz, cached.token

        media, ptz = self._services(camera)
        token = self._profile_token(media)

        with _SERVICE_CACHE_LOCK:
            _SERVICE_CACHE[key] = _PTZServiceCache(media=media, ptz=ptz, token=token, created_at=now)

        return media, ptz, token

    def _clear_cache(self, camera: Camera) -> None:
        camera_id = camera.id
        with _SERVICE_CACHE_LOCK:
            for key in list(_SERVICE_CACHE):
                if key[0] == camera_id:
                    _SERVICE_CACHE.pop(key, None)

    def _profiles(self, media) -> list[Any]:
        profiles = media.GetProfiles()
        if profiles is None:
            return []
        if isinstance(profiles, list):
            return profiles
        return [profiles]

    def _profile_token(self, media) -> str:
        profiles = self._profiles(media)
        if not profiles:
            raise ONVIFOperationError("Nessun profilo ONVIF trovato")

        for profile in profiles:
            if _get_value(profile, "PTZConfiguration"):
                token = _get_value(profile, "token")
                if token:
                    return token

        token = _get_value(profiles[0], "token")
        if not token:
            raise ONVIFOperationError("Profilo ONVIF senza token")
        return token

    def test_connection(self, camera: Camera) -> dict[str, Any]:
        try:
            device = self._connect(camera)
            media = device.create_media_service()
            profiles = self.get_profiles(camera, device=device, media=media)
            return {
                "ok": True,
                "message": f"Connessione ONVIF riuscita per {camera.name}",
                "profiles": profiles,
            }
        except ONVIFOperationError:
            raise
        except Exception as exc:
            logger.warning("ONVIF test failed for %s: %s", _camera_label(camera), exc)
            raise ONVIFOperationError(f"Test ONVIF fallito per {camera.name}") from exc

    def get_profiles(self, camera: Camera, device=None, media=None) -> list[dict[str, Any]]:
        try:
            if media is None:
                device = device or self._connect(camera)
                media = device.create_media_service()

            profiles = self._profiles(media)
            result: list[dict[str, Any]] = []

            for profile in profiles:
                token = _get_value(profile, "token")
                encoder = _get_value(profile, "VideoEncoderConfiguration")
                resolution = _get_value(encoder, "Resolution", {}) if encoder else {}
                width = _get_value(resolution, "Width")
                height = _get_value(resolution, "Height")
                stream_uri = None

                if token:
                    try:
                        request = media.create_type("GetStreamUri")
                        request.StreamSetup = {
                            "Stream": "RTP-Unicast",
                            "Transport": {"Protocol": "RTSP"},
                        }
                        request.ProfileToken = token
                        uri_response = media.GetStreamUri(request)
                        stream_uri = _get_value(uri_response, "Uri")
                    except Exception as exc:
                        logger.info(
                            "ONVIF stream URI not available for %s profile %s: %s",
                            _camera_label(camera),
                            token,
                            exc,
                        )

                result.append(
                    {
                        "token": token,
                        "name": _get_value(profile, "Name", token or "Profilo"),
                        "encoding": _get_value(encoder, "Encoding") if encoder else None,
                        "width": width,
                        "height": height,
                        "ptz": bool(_get_value(profile, "PTZConfiguration")),
                        "stream_uri": stream_uri,
                    }
                )

            return result
        except ONVIFOperationError:
            raise
        except Exception as exc:
            logger.warning("ONVIF profiles failed for %s: %s", _camera_label(camera), exc)
            raise ONVIFOperationError(f"Profili ONVIF non disponibili per {camera.name}") from exc

    def move(self, camera: Camera, direction: str, speed: float) -> None:
        direction = direction.lower()
        if direction == "stop":
            self.stop(camera)
            return
        if direction in {"zoom_in", "zoom_out"}:
            self.zoom(camera, direction, speed)
            return

        pan, tilt, _zoom = self._velocity_from_direction(direction, speed)
        self._continuous_move(camera, pan=pan, tilt=tilt, zoom=0)

    def zoom(self, camera: Camera, direction: str, speed: float) -> None:
        _pan, _tilt, zoom = self._velocity_from_direction(direction, speed)
        self._continuous_move(camera, pan=0, tilt=0, zoom=zoom)

    def pulse(self, camera: Camera, direction: str, speed: float, duration: float) -> None:
        direction = direction.lower()
        if direction == "stop":
            self.stop(camera)
            return

        pan, tilt, zoom = self._velocity_from_direction(direction, speed)
        duration = _clamp_duration(duration)
        with self._command_lock(camera):
            _media, ptz, token = self._services_with_token(camera)

            try:
                try:
                    self._continuous_move_request(
                        ptz,
                        token,
                        pan=pan,
                        tilt=tilt,
                        zoom=zoom,
                        timeout=duration,
                    )
                except Exception as exc:
                    logger.info(
                        "PTZ ContinuousMove with Timeout failed for %s, retrying without Timeout: %s",
                        _camera_label(camera),
                        exc,
                    )
                    self._continuous_move_request(ptz, token, pan=pan, tilt=tilt, zoom=zoom)

                time.sleep(duration)
                stop_errors = self._force_stop(ptz, token)
                if stop_errors:
                    logger.info(
                        "PTZ pulse stop fallbacks for %s had non-fatal errors: %s",
                        _camera_label(camera),
                        "; ".join(stop_errors),
                    )
                logger.info("PTZ pulse %s sent to %s", direction, _camera_label(camera))
            except Exception as exc:
                self._clear_cache(camera)
                logger.warning("PTZ pulse failed for %s: %s", _camera_label(camera), exc)
                raise ONVIFOperationError(f"Colpetto PTZ fallito per {camera.name}") from exc

    def _velocity_from_direction(self, direction: str, speed: float) -> tuple[float, float, float]:
        speed = _clamp_speed(speed)
        vectors = {
            "up": (0, speed, 0),
            "down": (0, -speed, 0),
            "left": (-speed, 0, 0),
            "right": (speed, 0, 0),
            "up_left": (-speed, speed, 0),
            "up_right": (speed, speed, 0),
            "down_left": (-speed, -speed, 0),
            "down_right": (speed, -speed, 0),
            "zoom_in": (0, 0, speed),
            "zoom_out": (0, 0, -speed),
        }

        if direction not in vectors:
            raise ONVIFOperationError(f"Direzione PTZ non valida: {direction}")
        return vectors[direction]

    def _continuous_move(self, camera: Camera, pan: float, tilt: float, zoom: float) -> None:
        with self._command_lock(camera):
            _media, ptz, token = self._services_with_token(camera)

            try:
                self._continuous_move_request(ptz, token, pan=pan, tilt=tilt, zoom=zoom)
                logger.info("PTZ ContinuousMove sent to %s", _camera_label(camera))
            except Exception as exc:
                self._clear_cache(camera)
                logger.warning("PTZ ContinuousMove failed for %s: %s", _camera_label(camera), exc)
                raise ONVIFOperationError(f"Comando PTZ fallito per {camera.name}") from exc

    def _continuous_move_request(
        self,
        ptz,
        token: str,
        pan: float,
        tilt: float,
        zoom: float,
        timeout: float | None = None,
    ) -> None:
        request = ptz.create_type("ContinuousMove")
        request.ProfileToken = token
        velocity: dict[str, Any] = {}
        if pan or tilt:
            velocity["PanTilt"] = {"x": pan, "y": tilt}
        if zoom:
            velocity["Zoom"] = {"x": zoom}
        request.Velocity = velocity
        if timeout is not None:
            request.Timeout = _duration_value(timeout)
        ptz.ContinuousMove(request)

    def stop(self, camera: Camera) -> None:
        with self._command_lock(camera):
            _media, ptz, token = self._services_with_token(camera)

            try:
                stop_errors = self._force_stop(ptz, token)
                if stop_errors:
                    logger.info(
                        "PTZ Stop fallbacks for %s had non-fatal errors: %s",
                        _camera_label(camera),
                        "; ".join(stop_errors),
                    )
                logger.info("PTZ Stop sent to %s", _camera_label(camera))
            except Exception as exc:
                self._clear_cache(camera)
                logger.warning("PTZ Stop failed for %s: %s", _camera_label(camera), exc)
                raise ONVIFOperationError(f"Stop PTZ fallito per {camera.name}") from exc

    def _stop_request(self, ptz, token: str, pan_tilt: bool | None = True, zoom: bool | None = True) -> None:
        request = ptz.create_type("Stop")
        request.ProfileToken = token
        if pan_tilt is not None:
            request.PanTilt = pan_tilt
        if zoom is not None:
            request.Zoom = zoom
        ptz.Stop(request)

    def _zero_velocity_request(self, ptz, token: str) -> None:
        request = ptz.create_type("ContinuousMove")
        request.ProfileToken = token
        request.Velocity = {
            "PanTilt": {"x": 0, "y": 0},
            "Zoom": {"x": 0},
        }
        request.Timeout = _duration_value(0.05)
        ptz.ContinuousMove(request)

    def _force_stop(self, ptz, token: str) -> list[str]:
        attempts = [
            ("Stop PanTilt+Zoom", lambda: self._stop_request(ptz, token, pan_tilt=True, zoom=True)),
            ("Zero velocity", lambda: self._zero_velocity_request(ptz, token)),
            ("Stop PanTilt only", lambda: self._stop_request(ptz, token, pan_tilt=True, zoom=None)),
            ("Stop Zoom only", lambda: self._stop_request(ptz, token, pan_tilt=None, zoom=True)),
        ]
        errors: list[str] = []
        success = False

        for label, operation in attempts:
            try:
                operation()
                success = True
            except Exception as exc:
                errors.append(f"{label}: {exc.__class__.__name__}")

        if not success:
            raise ONVIFOperationError("La camera non ha accettato nessun comando Stop ONVIF")

        return errors

    def status(self, camera: Camera) -> dict[str, Any]:
        with self._command_lock(camera):
            _media, ptz, token = self._services_with_token(camera)

            try:
                request = ptz.create_type("GetStatus")
                request.ProfileToken = token
                status = ptz.GetStatus(request)
                return serialize_object(status) or {}
            except Exception as exc:
                self._clear_cache(camera)
                logger.warning("PTZ status failed for %s: %s", _camera_label(camera), exc)
                raise ONVIFOperationError(f"Stato PTZ non disponibile per {camera.name}") from exc
