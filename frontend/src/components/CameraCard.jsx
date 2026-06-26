import { Settings, Wifi, WifiOff } from "lucide-react";
import PTZControls from "./PTZControls.jsx";

function statusClass(status, camera) {
  if (!camera.enabled) return "offline";
  return status?.state || "info";
}

function statusLabel(status, camera) {
  if (!camera.enabled) return "Disabilitata";
  return status?.message || "Pronta";
}

export default function CameraCard({
  camera,
  status,
  selected,
  showPTZ,
  defaultSize,
  onSelect,
  onPulsePTZ,
  onStopPTZ,
  onOpenSettings,
}) {
  const size = camera.dashboard_size || defaultSize || "medium";
  const state = statusClass(status, camera);

  return (
    <article
      className={`camera-card ${selected ? "selected" : ""} size-${size}`}
      onClick={onSelect}
    >
      <div className="camera-card-header">
        <div>
          <h2>{camera.name}</h2>
          <p>{camera.host}:{camera.onvif_port}</p>
        </div>
        <div className="camera-actions">
          <span className={`status-pill ${state}`} title={statusLabel(status, camera)}>
            {state === "offline" ? <WifiOff size={14} /> : <Wifi size={14} />}
            {state === "checking"
              ? "Verifica"
              : state === "online"
                ? "Online"
                : state === "offline"
                  ? "Offline"
                  : "Pronta"}
          </span>
          <button
            className="icon-button"
            onClick={(event) => {
              event.stopPropagation();
              onOpenSettings();
            }}
            aria-label={`Impostazioni ${camera.name}`}
            title="Impostazioni"
          >
            <Settings size={18} />
          </button>
        </div>
      </div>

      <div className="video-frame">
        <iframe
          title={`Live ${camera.name}`}
          src={camera.stream_url}
          allow="autoplay; fullscreen; camera; microphone"
        />
      </div>

      {showPTZ ? (
        <PTZControls
          disabled={!camera.enabled}
          onPulse={(direction, duration) => {
            onSelect();
            onPulsePTZ(direction, duration);
          }}
          onStop={() => {
            onSelect();
            onStopPTZ();
          }}
        />
      ) : null}
    </article>
  );
}
