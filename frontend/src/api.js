const API_BASE = "/api";

export function getStoredToken() {
  return localStorage.getItem("roomsense_token");
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("roomsense_token", token);
  } else {
    localStorage.removeItem("roomsense_token");
  }
}

export async function apiFetch(path, options = {}) {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return null;
  }

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json()
    : await res.text();

  if (!res.ok) {
    const msg =
      typeof data === "object" && data?.detail
        ? Array.isArray(data.detail)
          ? data.detail.map((d) => d.msg).join(", ")
          : data.detail
        : `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  // Auth
  login: (email, password) =>
    apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (name, email, password) =>
    apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    }),
  me: () => apiFetch("/auth/me"),

  // Catalog
  listCatalog: (includeInactive = false) =>
    apiFetch(`/catalog?include_inactive=${includeInactive}`),
  createCatalogItem: (payload) =>
    apiFetch("/catalog", { method: "POST", body: JSON.stringify(payload) }),
  updateCatalogItem: (id, payload) =>
    apiFetch(`/catalog/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteCatalogItem: (id) =>
    apiFetch(`/catalog/${id}`, { method: "DELETE" }),

  // Admin
  listUsers: () => apiFetch("/admin/users"),
  updateUser: (id, payload) =>
    apiFetch(`/admin/users/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  getAdminStats: () => apiFetch("/admin/stats"),

  // Projects
  listProjects: () => apiFetch("/projects"),
  createProject: (payload) =>
    apiFetch("/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProject: (id) => apiFetch(`/projects/${id}`),
  deleteProject: (id) => apiFetch(`/projects/${id}`, { method: "DELETE" }),
  updateRoom: (projectId, payload) =>
    apiFetch(`/projects/${projectId}/room`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Versions
  saveVersion: (projectId, payload) =>
    apiFetch(`/projects/${projectId}/versions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  compareVersions: (projectId, versionAId, versionBId) =>
    apiFetch(
      `/projects/${projectId}/versions/compare?version_a_id=${versionAId}&version_b_id=${versionBId}`
    ),

  // Validation & AI Optimization
  validateLayout: (projectId, items) =>
    apiFetch(`/projects/${projectId}/validate`, {
      method: "POST",
      body: JSON.stringify({ items }),
    }),
  optimizeLayout: (projectId, items, iterations = 450, numSuggestions = 3) =>
    apiFetch(`/projects/${projectId}/optimize`, {
      method: "POST",
      body: JSON.stringify({
        items,
        iterations,
        num_suggestions: numSuggestions,
      }),
    }),

  // Scanning & Calibration
  uploadScanMedia: (projectId, files) => {
    const fd = new FormData();
    for (const file of files) {
      fd.append("files", file);
    }
    return apiFetch(`/projects/${projectId}/scan/upload`, {
      method: "POST",
      body: fd,
    });
  },
  getScanJob: (projectId, jobId) =>
    apiFetch(`/projects/${projectId}/scan/${jobId}`),
  getPointCloud: (projectId, jobId) =>
    apiFetch(`/projects/${projectId}/scan/${jobId}/point-cloud`),
  calibrateScan: (projectId, jobId, payload) =>
    apiFetch(`/projects/${projectId}/scan/${jobId}/calibrate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
