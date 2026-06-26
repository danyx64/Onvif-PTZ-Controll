import { ArrowDown, ArrowUp, Eye, EyeOff, Save } from "lucide-react";
import { useState } from "react";

export default function DashboardSettings({
  cameras,
  settings,
  onSaveSettings,
  onUpdateCamera,
  onReorder,
}) {
  const [localSettings, setLocalSettings] = useState(settings);

  function updateLocal(key, value) {
    const next = { ...localSettings, [key]: value };
    setLocalSettings(next);
    onSaveSettings(next);
  }

  function move(cameraId, delta) {
    const ordered = [...cameras].sort((a, b) => a.grid_order - b.grid_order || a.id - b.id);
    const index = ordered.findIndex((camera) => camera.id === cameraId);
    const nextIndex = index + delta;
    if (index < 0 || nextIndex < 0 || nextIndex >= ordered.length) {
      return;
    }
    const [item] = ordered.splice(index, 1);
    ordered.splice(nextIndex, 0, item);
    onReorder(ordered.map((camera) => camera.id));
  }

  return (
    <aside className="dashboard-settings">
      <div className="section-title compact">
        <div>
          <h2>Dashboard</h2>
          <p>Layout e controlli.</p>
        </div>
      </div>

      <label>
        Dimensione default
        <select
          value={settings.default_card_size}
          onChange={(event) => updateLocal("default_card_size", event.target.value)}
        >
          <option value="small">Small</option>
          <option value="medium">Medium</option>
          <option value="large">Large</option>
        </select>
      </label>

      <button
        className="toggle-row"
        onClick={() => updateLocal("show_ptz_controls", !settings.show_ptz_controls)}
      >
        {settings.show_ptz_controls ? <Eye size={18} /> : <EyeOff size={18} />}
        {settings.show_ptz_controls ? "PTZ visibile" : "PTZ nascosto"}
      </button>

      <div className="camera-order-list">
        {cameras.map((camera) => (
          <div className="camera-order-item" key={camera.id}>
            <div>
              <strong>{camera.name}</strong>
              <select
                value={camera.dashboard_size}
                onChange={(event) => onUpdateCamera(camera.id, { dashboard_size: event.target.value })}
              >
                <option value="small">Small</option>
                <option value="medium">Medium</option>
                <option value="large">Large</option>
              </select>
            </div>
            <div className="order-buttons">
              <button className="icon-button" title="Su" onClick={() => move(camera.id, -1)}>
                <ArrowUp size={16} />
              </button>
              <button className="icon-button" title="Giu" onClick={() => move(camera.id, 1)}>
                <ArrowDown size={16} />
              </button>
            </div>
          </div>
        ))}
      </div>

      <button className="primary-button full" onClick={() => onSaveSettings(settings)}>
        <Save size={18} />
        Salva layout
      </button>
    </aside>
  );
}
