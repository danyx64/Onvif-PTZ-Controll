import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LayoutGrid, MonitorCog, Moon, RefreshCcw, Sun, Video } from "lucide-react";
import { api } from "./api.js";
import CameraGrid from "./components/CameraGrid.jsx";
import CameraSettings from "./components/CameraSettings.jsx";
import DashboardSettings from "./components/DashboardSettings.jsx";

const MOVEMENT_KEYS = new Set(["w", "a", "s", "d"]);
const PTZ_SPEED = 1;
const KEYBOARD_PULSE_INTERVAL = 90;
const MOVE_PULSE_DURATION = 0.07;

const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));

function isTypingTarget(target) {
  if (!target) {
    return false;
  }
  const tagName = target.tagName;
  return (
    target.isContentEditable ||
    tagName === "INPUT" ||
    tagName === "TEXTAREA" ||
    tagName === "SELECT"
  );
}

function directionFromKeys(keys) {
  const up = keys.has("w");
  const down = keys.has("s");
  const left = keys.has("a");
  const right = keys.has("d");

  if (up && left) return "up_left";
  if (up && right) return "up_right";
  if (down && left) return "down_left";
  if (down && right) return "down_right";
  if (up) return "up";
  if (down) return "down";
  if (left) return "left";
  if (right) return "right";
  return null;
}

function readInitialTheme() {
  try {
    const saved = localStorage.getItem("onvif-ptz-dashboard-theme");
    if (saved === "dark" || saved === "light") {
      return saved;
    }
    if (window.matchMedia?.("(prefers-color-scheme: dark)").matches) {
      return "dark";
    }
  } catch {
    // Ignore storage errors in private or restricted browser modes.
  }
  return "light";
}

export default function App() {
  const [view, setView] = useState("dashboard");
  const [theme, setTheme] = useState(readInitialTheme);
  const [cameras, setCameras] = useState([]);
  const [settings, setSettings] = useState({
    default_card_size: "medium",
    show_ptz_controls: true,
  });
  const [selectedId, setSelectedId] = useState(null);
  const [editingCameraId, setEditingCameraId] = useState(null);
  const [statuses, setStatuses] = useState({});
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const pressedKeys = useRef(new Set());
  const keyboardPulse = useRef({ direction: null, time: 0 });

  const sortedCameras = useMemo(
    () => [...cameras].sort((a, b) => a.grid_order - b.grid_order || a.id - b.id),
    [cameras],
  );
  const dashboardCameras = useMemo(
    () => sortedCameras.filter((camera) => camera.enabled),
    [sortedCameras],
  );
  const hasStatusMessages = loading || notice || error;

  const testVisibleCameras = useCallback(async (items) => {
    items
      .filter((camera) => camera.enabled)
      .forEach(async (camera) => {
        setStatuses((current) => ({
          ...current,
          [camera.id]: { state: "checking", message: "Verifica" },
        }));
        try {
          const result = await api.testCamera(camera.id);
          setStatuses((current) => ({
            ...current,
            [camera.id]: {
              state: result.ok ? "online" : "offline",
              message: result.ok ? "ONVIF OK" : result.message,
            },
          }));
        } catch (err) {
          setStatuses((current) => ({
            ...current,
            [camera.id]: { state: "offline", message: err.message },
          }));
        }
      });
  }, []);

  const refresh = useCallback(
    async ({ test = false, attempts = 1 } = {}) => {
      setLoading(true);
      setError("");
      try {
        for (let attempt = 1; attempt <= attempts; attempt += 1) {
          try {
            const [dashboardData, cameraList] = await Promise.all([
              api.getDashboard(),
              api.listCameras(),
            ]);
            setSettings(dashboardData.settings);
            setCameras(cameraList);
            const enabled = cameraList.filter((camera) => camera.enabled);
            setSelectedId((current) => current || enabled[0]?.id || null);
            if (test) {
              testVisibleCameras(cameraList);
            }
            setError("");
            return;
          } catch (err) {
            const retriable = !err.status || err.status >= 500;
            if (attempt < attempts && retriable) {
              setError("API in avvio, riprovo...");
              await sleep(2000);
              continue;
            }
            throw err;
          }
        }
      } catch (err) {
        setError(err.status === 401 ? "API ancora protetta: aggiorna immagini e compose." : err.message);
      } finally {
        setLoading(false);
      }
    },
    [testVisibleCameras],
  );

  useEffect(() => {
    try {
      localStorage.removeItem("onvif-ptz-dashboard-auth");
    } catch {
      // Ignore storage errors in private or restricted browser modes.
    }
    refresh({ attempts: 10 });
  }, [refresh]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("onvif-ptz-dashboard-theme", theme);
    } catch {
      // Ignore storage errors in private or restricted browser modes.
    }
  }, [theme]);

  const sendPTZ = useCallback(
    async (cameraId, direction, duration) => {
      if (!cameraId || !direction) return;
      try {
        const pulseDuration = duration ?? MOVE_PULSE_DURATION;
        const result = await api.ptzMove(cameraId, direction, PTZ_SPEED, pulseDuration);

        if (result?.ok === false) {
          setNotice(result.message);
        }
      } catch (err) {
        setNotice(err.message);
      }
    },
    [],
  );

  const sendStop = useCallback(async (cameraId = selectedId) => {
    if (!cameraId) return;
    try {
      const result = await api.ptzStop(cameraId);
      if (result?.ok === false) {
        setNotice(result.message);
      }
    } catch (err) {
      setNotice(err.message);
    }
  }, [selectedId]);

  useEffect(() => {
    function onKeyDown(event) {
      if (isTypingTarget(event.target) || !selectedId || view !== "dashboard") return;
      const key = event.key.toLowerCase();

      if (!MOVEMENT_KEYS.has(key)) return;
      event.preventDefault();

      const now = window.performance.now();
      pressedKeys.current.add(key);
      const direction = directionFromKeys(pressedKeys.current);
      const canSend =
        direction &&
        (direction !== keyboardPulse.current.direction ||
          now - keyboardPulse.current.time >= KEYBOARD_PULSE_INTERVAL);

      if (canSend) {
        keyboardPulse.current = { direction, time: now };
        sendPTZ(selectedId, direction, MOVE_PULSE_DURATION);
      }
    }

    function onKeyUp(event) {
      if (!selectedId || view !== "dashboard") return;
      const key = event.key.toLowerCase();

      if (!MOVEMENT_KEYS.has(key)) return;
      event.preventDefault();

      pressedKeys.current.delete(key);
      sendStop(selectedId);

      if (!directionFromKeys(pressedKeys.current)) {
        keyboardPulse.current = { direction: null, time: 0 };
      }
    }

    function onBlur() {
      pressedKeys.current.clear();
      keyboardPulse.current = { direction: null, time: 0 };
      sendStop(selectedId);
    }

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onBlur);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
      pressedKeys.current.clear();
      keyboardPulse.current = { direction: null, time: 0 };
    };
  }, [selectedId, sendPTZ, sendStop, view]);

  async function saveCamera(payload, id = null) {
    if (id) {
      await api.updateCamera(id, payload);
      setNotice("Camera aggiornata");
    } else {
      await api.createCamera(payload);
      setNotice("Camera aggiunta");
    }
    await refresh();
  }

  async function deleteCamera(id) {
    await api.deleteCamera(id);
    if (selectedId === id) {
      setSelectedId(null);
    }
    setNotice("Camera eliminata");
    await refresh();
  }

  async function updateDashboardSettings(payload) {
    const next = await api.updateDashboardSettings(payload);
    setSettings(next);
    setNotice("Dashboard aggiornata");
  }

  async function updateCameraDashboard(id, payload) {
    await api.updateCameraDashboard(id, payload);
    await refresh();
  }

  async function reorderCameras(ids) {
    await Promise.all(ids.map((id, index) => api.updateCameraDashboard(id, { grid_order: index })));
    await refresh();
  }

  async function reloadGo2RTC() {
    const result = await api.reloadGo2RTC();
    setNotice(result.message);
    await refresh();
    return result;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-title">
          <Video size={24} />
          <div>
            <h1>ONVIF PTZ Dashboard</h1>
          </div>
        </div>

        <nav className="topbar-actions">
          <button
            className={view === "dashboard" ? "nav-button active" : "nav-button"}
            onClick={() => setView("dashboard")}
          >
            <LayoutGrid size={18} />
            Dashboard
          </button>
          <button
            className={view === "settings" ? "nav-button active" : "nav-button"}
            onClick={() => setView("settings")}
          >
            <MonitorCog size={18} />
            Telecamere
          </button>
          <button className="icon-text-button" onClick={() => refresh()}>
            <RefreshCcw size={18} />
            Aggiorna
          </button>
          <button
            className="icon-button"
            onClick={() => setTheme((current) => (current === "dark" ? "light" : "dark"))}
            aria-label={theme === "dark" ? "Modalita chiara" : "Modalita scura"}
            title={theme === "dark" ? "Modalita chiara" : "Modalita scura"}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </nav>
      </header>

      {hasStatusMessages ? (
        <section className="status-strip">
          {loading ? <span className="status-pill checking">Caricamento</span> : null}
          {notice ? <span className="status-pill info">{notice}</span> : null}
          {error ? <span className="status-pill offline">{error}</span> : null}
        </section>
      ) : null}

      {view === "dashboard" ? (
        <main className="dashboard-layout">
          <CameraGrid
            cameras={dashboardCameras}
            settings={settings}
            statuses={statuses}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onPulsePTZ={(cameraId, direction, duration) => sendPTZ(cameraId, direction, duration)}
            onStopPTZ={(cameraId) => sendStop(cameraId)}
            onOpenSettings={(cameraId) => {
              setEditingCameraId(cameraId);
              setView("settings");
            }}
          />
        </main>
      ) : (
        <main className="settings-layout">
          <div className="settings-stack">
            <CameraSettings
              cameras={sortedCameras}
              statuses={statuses}
              editingCameraId={editingCameraId}
              onEditingCameraChange={setEditingCameraId}
              onSave={saveCamera}
              onDelete={deleteCamera}
              onTest={api.testCamera}
              onProfiles={api.mediaProfiles}
              onReloadGo2RTC={reloadGo2RTC}
            />
            <DashboardSettings
              cameras={sortedCameras}
              settings={settings}
              onSaveSettings={updateDashboardSettings}
              onUpdateCamera={updateCameraDashboard}
              onReorder={reorderCameras}
            />
          </div>
        </main>
      )}
    </div>
  );
}
