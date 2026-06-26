from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


DashboardSize = Literal["small", "medium", "large"]
PTZDirection = Literal[
    "up",
    "down",
    "left",
    "right",
    "up_left",
    "up_right",
    "down_left",
    "down_right",
    "zoom_in",
    "zoom_out",
    "stop",
]


class CameraBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    host: str = Field(..., min_length=1, max_length=255)
    onvif_port: int = Field(default=8000, ge=1, le=65535)
    username: str = Field(default="", max_length=120)
    enabled: bool = True
    stream_name: str | None = Field(default=None, max_length=80)
    grid_order: int = 0
    dashboard_size: DashboardSize = "medium"


class CameraCreate(CameraBase):
    password: str = Field(default="", max_length=255)


class CameraUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    host: str | None = Field(default=None, min_length=1, max_length=255)
    onvif_port: int | None = Field(default=None, ge=1, le=65535)
    username: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, max_length=255)
    enabled: bool | None = None
    stream_name: str | None = Field(default=None, max_length=80)
    grid_order: int | None = None
    dashboard_size: DashboardSize | None = None


class CameraRead(BaseModel):
    id: int
    name: str
    host: str
    onvif_port: int
    username: str
    enabled: bool
    stream_name: str
    grid_order: int
    dashboard_size: DashboardSize
    password_set: bool
    stream_url: str

    model_config = ConfigDict(from_attributes=True)


class ONVIFTestResponse(BaseModel):
    ok: bool
    message: str
    profiles: list[dict[str, Any]] = []


class PTZMoveRequest(BaseModel):
    direction: PTZDirection
    speed: float = Field(default=1.0, ge=0.01, le=1.0)
    duration: float = Field(default=0.07, ge=0.05, le=1.0)


class PTZZoomRequest(BaseModel):
    direction: Literal["zoom_in", "zoom_out"]
    speed: float = Field(default=1.0, ge=0.01, le=1.0)
    duration: float = Field(default=0.07, ge=0.05, le=1.0)


class PTZResponse(BaseModel):
    ok: bool
    message: str
    data: dict[str, Any] | None = None


class DashboardSettingsRead(BaseModel):
    default_card_size: DashboardSize
    show_ptz_controls: bool


class DashboardSettingsUpdate(BaseModel):
    default_card_size: DashboardSize | None = None
    show_ptz_controls: bool | None = None


class CameraDashboardUpdate(BaseModel):
    grid_order: int | None = None
    dashboard_size: DashboardSize | None = None


class Go2RTCReloadResponse(BaseModel):
    ok: bool
    message: str
    config_path: str
    streams: list[str]
