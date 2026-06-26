import { useEffect, useMemo, useState } from "react";
import { Plus, RefreshCcw, Save, Search, Trash2 } from "lucide-react";

const emptyForm = {
  name: "",
  host: "",
  onvif_port: 8000,
  username: "admin",
  password: "",
  enabled: true,
  stream_name: "",
  grid_order: 0,
  dashboard_size: "medium",
};

export default function CameraSettings({
  cameras,
  statuses,
  editingCameraId,
  onEditingCameraChange,
  onSave,
  onDelete,
  onTest,
  onProfiles,
  onReloadGo2RTC,
}) {
  const [form, setForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const editingCamera = useMemo(
    () => cameras.find((camera) => camera.id === editingCameraId) || null,
    [cameras, editingCameraId],
  );

  useEffect(() => {
    if (editingCamera) {
      setForm({
        name: editingCamera.name,
        host: editingCamera.host,
        onvif_port: editingCamera.onvif_port,
        username: editingCamera.username || "",
        password: "",
        enabled: editingCamera.enabled,
        stream_name: editingCamera.stream_name,
        grid_order: editingCamera.grid_order,
        dashboard_size: editingCamera.dashboard_size,
      });
    } else {
      setForm({ ...emptyForm, grid_order: cameras.length });
    }
  }, [editingCamera, cameras.length]);

  function updateField(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      const payload = {
        ...form,
        onvif_port: Number(form.onvif_port),
        grid_order: Number(form.grid_order),
        stream_name: form.stream_name.trim() || null,
      };
      if (editingCamera && !payload.password) {
        delete payload.password;
      }
      await onSave(payload, editingCamera?.id || null);
      onEditingCameraChange(null);
      setForm({ ...emptyForm, grid_order: cameras.length + 1 });
    } catch (err) {
      setResult({ ok: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function runTest(camera) {
    setBusy(true);
    setResult(null);
    try {
      const response = await onTest(camera.id);
      setResult(response);
    } catch (err) {
      setResult({ ok: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function loadProfiles(camera) {
    setBusy(true);
    setResult(null);
    try {
      const response = await onProfiles(camera.id);
      setResult({
        ok: response.ok,
        message: response.ok ? "Profili ONVIF letti" : response.message,
        profiles: response.profiles,
      });
    } catch (err) {
      setResult({ ok: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function regenerate() {
    setBusy(true);
    setResult(null);
    try {
      const response = await onReloadGo2RTC();
      setResult({
        ok: response.ok,
        message: response.message,
        profiles: response.streams.map((stream) => ({ name: stream, token: stream })),
      });
    } catch (err) {
      setResult({ ok: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="settings-panel">
      <div className="section-title">
        <div>
          <h2>Telecamere</h2>
          <p>Configurazione ONVIF e stream go2rtc.</p>
        </div>
        <button className="icon-text-button" onClick={regenerate} disabled={busy}>
          <RefreshCcw size={18} />
          Rigenera go2rtc
        </button>
      </div>

      <div className="settings-grid">
        <aside className="camera-list">
          {cameras.map((camera) => {
            const status = statuses[camera.id];
            return (
              <button
                key={camera.id}
                className={editingCameraId === camera.id ? "camera-list-item active" : "camera-list-item"}
                onClick={() => onEditingCameraChange(camera.id)}
              >
                <span>{camera.name}</span>
                <small>{status?.message || camera.stream_name}</small>
              </button>
            );
          })}
          <button className="camera-list-item add" onClick={() => onEditingCameraChange(null)}>
            <Plus size={16} />
            Nuova camera
          </button>
        </aside>

        <form className="camera-form" onSubmit={submit}>
          <div className="form-row two">
            <label>
              Nome
              <input value={form.name} onChange={(event) => updateField("name", event.target.value)} required />
            </label>
            <label>
              Host
              <input value={form.host} onChange={(event) => updateField("host", event.target.value)} required />
            </label>
          </div>

          <div className="form-row three">
            <label>
              Porta ONVIF
              <input
                type="number"
                min="1"
                max="65535"
                value={form.onvif_port}
                onChange={(event) => updateField("onvif_port", event.target.value)}
              />
            </label>
            <label>
              Utente
              <input value={form.username} onChange={(event) => updateField("username", event.target.value)} />
            </label>
            <label>
              Password
              <input
                type="password"
                value={form.password}
                placeholder={editingCamera?.password_set ? "Lascia vuoto per mantenere" : ""}
                onChange={(event) => updateField("password", event.target.value)}
              />
            </label>
          </div>

          <div className="form-row three">
            <label>
              Stream
              <input
                value={form.stream_name}
                onChange={(event) => updateField("stream_name", event.target.value)}
                placeholder="camera-ingresso"
              />
            </label>
            <label>
              Ordine
              <input
                type="number"
                value={form.grid_order}
                onChange={(event) => updateField("grid_order", event.target.value)}
              />
            </label>
            <label>
              Dimensione
              <select
                value={form.dashboard_size}
                onChange={(event) => updateField("dashboard_size", event.target.value)}
              >
                <option value="small">Small</option>
                <option value="medium">Medium</option>
                <option value="large">Large</option>
              </select>
            </label>
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={form.enabled}
              onChange={(event) => updateField("enabled", event.target.checked)}
            />
            Abilitata
          </label>

          <div className="form-actions">
            <button className="primary-button" type="submit" disabled={busy}>
              <Save size={18} />
              Salva
            </button>
            {editingCamera ? (
              <>
                <button type="button" className="icon-text-button" onClick={() => runTest(editingCamera)} disabled={busy}>
                  <Search size={18} />
                  Test ONVIF
                </button>
                <button type="button" className="icon-text-button" onClick={() => loadProfiles(editingCamera)} disabled={busy}>
                  <Search size={18} />
                  Profili
                </button>
                <button
                  type="button"
                  className="danger-button"
                  onClick={() => {
                    if (window.confirm(`Eliminare ${editingCamera.name}?`)) {
                      onDelete(editingCamera.id);
                    }
                  }}
                  disabled={busy}
                >
                  <Trash2 size={18} />
                  Elimina
                </button>
              </>
            ) : null}
          </div>

          {result ? (
            <div className={result.ok ? "result-box ok" : "result-box fail"}>
              <strong>{result.ok ? "OK" : "Errore"}</strong>
              <p>{result.message}</p>
              {result.profiles?.length ? (
                <ul>
                  {result.profiles.map((profile) => (
                    <li key={profile.token || profile.name}>
                      {profile.name || profile.token}
                      {profile.width ? ` - ${profile.width}x${profile.height}` : ""}
                      {profile.ptz ? " - PTZ" : ""}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </form>
      </div>
    </section>
  );
}
