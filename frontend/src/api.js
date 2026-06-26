const API_BASE = import.meta.env.VITE_API_BASE || "/api";

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  let body = options.body;

  if (body && typeof body !== "string" && !(body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    body,
  });

  if (response.status === 401) {
    const error = new Error("UNAUTHORIZED");
    error.status = 401;
    throw error;
  }

  if (!response.ok) {
    let message = `Errore HTTP ${response.status}`;
    try {
      const payload = await response.json();
      message = payload.detail || payload.message || message;
    } catch {
      message = response.statusText || message;
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

export const api = {
  me: () => request("/auth/me"),
  listCameras: () => request("/cameras"),
  createCamera: (payload) => request("/cameras", { method: "POST", body: payload }),
  updateCamera: (id, payload) => request(`/cameras/${id}`, { method: "PUT", body: payload }),
  deleteCamera: (id) => request(`/cameras/${id}`, { method: "DELETE" }),
  testCamera: (id) => request(`/cameras/${id}/test`, { method: "POST" }),
  mediaProfiles: (id) => request(`/cameras/${id}/media-profiles`),
  reloadGo2RTC: () => request("/cameras/go2rtc/reload", { method: "POST" }),
  getDashboard: () => request("/dashboard"),
  getDashboardSettings: () => request("/dashboard/settings"),
  updateDashboardSettings: (payload) =>
    request("/dashboard/settings", { method: "PUT", body: payload }),
  updateCameraDashboard: (id, payload) =>
    request(`/dashboard/cameras/${id}`, { method: "PUT", body: payload }),
  ptzMove: (id, direction, speed, duration = 0.07) =>
    request(`/cameras/${id}/ptz/move`, { method: "POST", body: { direction, speed, duration } }),
  ptzStop: (id) => request(`/cameras/${id}/ptz/stop`, { method: "POST" }),
  ptzStatus: (id) => request(`/cameras/${id}/ptz/status`),
};
