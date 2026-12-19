import { useEffect, useState } from "react";
import {
  Camera,
  FolderOpen,
  Layers,
  LogOut,
  Plus,
  Ruler,
  Shield,
  Trash2,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";
import { api } from "../api";

export default function ProjectsDashboard({
  user,
  onOpenProject,
  onOpenAdmin,
  onLogout,
}) {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    name: "",
    description: "",
    creation_mode: "manual",
    length: 4.5,
    width: 3.5,
    height: 2.8,
    seed_starter_kitchen: true,
  });
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  async function loadProjects() {
    setLoading(true);
    try {
      const list = await api.listProjects();
      setProjects(list);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProjects();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setCreating(true);
    setError("");
    try {
      const created = await api.createProject({
        ...form,
        length: Number(form.length),
        width: Number(form.width),
        height: Number(form.height),
      });
      setShowCreate(false);
      onOpenProject(created.id, form.creation_mode === "scan" ? "scan" : "editor");
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(id, name) {
    if (!window.confirm(`Delete project "${name}" and all its versions?`)) return;
    try {
      await api.deleteProject(id);
      setProjects((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <Layers size={17} />
          </div>
          <span>RoomSense Studio</span>
          <span className="badge badge-teal">Kitchen v1</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 13, color: "var(--text-muted)" }}>
            {user.name}{" "}
            <span className="badge badge-teal" style={{ marginLeft: 4 }}>
              {user.role}
            </span>
          </span>
          {user.role === "admin" && (
            <button className="btn btn-sm" onClick={onOpenAdmin}>
              <Shield size={14} /> Admin Console
            </button>
          )}
          <button className="btn btn-sm" onClick={onLogout}>
            <LogOut size={14} /> Logout
          </button>
        </div>
      </header>

      <main style={{ maxWidth: 1120, width: "100%", margin: "0 auto", padding: 28 }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 12,
            marginBottom: 22,
          }}
        >
          <div>
            <h1 style={{ margin: 0, fontSize: 24 }}>Your Room Projects</h1>
            <p style={{ margin: "4px 0 0", color: "var(--text-muted)", fontSize: 14 }}>
              Create a rectangular kitchen manually or scan from photos/video, then validate and optimize in 3D.
            </p>
          </div>
          <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
            <Plus size={16} /> New Kitchen Project
          </button>
        </div>

        {error && (
          <div
            className="card"
            style={{
              marginBottom: 16,
              borderColor: "rgba(239,68,68,0.4)",
              background: "var(--danger-soft)",
              color: "#fecaca",
            }}
          >
            {error}
          </div>
        )}

        {loading ? (
          <div className="card" style={{ color: "var(--text-muted)" }}>
            Loading projects...
          </div>
        ) : projects.length === 0 ? (
          <div className="card" style={{ textAlign: "center", padding: 48 }}>
            <h3 style={{ marginTop: 0 }}>No projects yet</h3>
            <p style={{ color: "var(--text-muted)", fontSize: 14 }}>
              Start by entering room dimensions or uploading room photos/video.
            </p>
            <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
              <Plus size={16} /> Create First Project
            </button>
          </div>
        ) : (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(310px, 1fr))",
              gap: 16,
            }}
          >
            {projects.map((p) => (
              <div
                key={p.id}
                className="card"
                style={{
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  gap: 14,
                }}
              >
                <div>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: 8,
                    }}
                  >
                    <h3 style={{ margin: 0, fontSize: 16 }}>{p.name}</h3>
                    <span className="badge badge-teal">
                      {p.creation_mode === "scan" ? (
                        <>
                          <Camera size={11} /> Scanned
                        </>
                      ) : (
                        <>
                          <Ruler size={11} /> Manual
                        </>
                      )}
                    </span>
                  </div>
                  <p
                    style={{
                      margin: "8px 0 0",
                      color: "var(--text-muted)",
                      fontSize: 13,
                      lineHeight: 1.45,
                    }}
                  >
                    {p.description || "Rectangular kitchen interior design project."}
                  </p>
                </div>

                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <span className="badge badge-teal">{p.version_count} version(s)</span>
                  {p.latest_score !== null && (
                    <span
                      className={`badge ${
                        p.latest_score >= 80 ? "badge-ok" : "badge-warn"
                      }`}
                    >
                      Score {p.latest_score}/100
                    </span>
                  )}
                  {p.warning_count > 0 ? (
                    <span className="badge badge-warn">
                      <AlertTriangle size={11} /> {p.warning_count} issue(s)
                    </span>
                  ) : (
                    <span className="badge badge-ok">
                      <CheckCircle2 size={11} /> Valid
                    </span>
                  )}
                </div>

                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    className="btn btn-primary"
                    style={{ flex: 1 }}
                    onClick={() => onOpenProject(p.id, "editor")}
                  >
                    <FolderOpen size={14} /> Open 3D Studio
                  </button>
                  <button
                    className="btn btn-danger btn-sm"
                    title="Delete project"
                    onClick={() => handleDelete(p.id, p.name)}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {showCreate && (
        <div className="modal-backdrop">
          <div className="modal-card" style={{ maxWidth: 540 }}>
            <h2 style={{ marginTop: 0 }}>Create New Kitchen Project</h2>
            <form onSubmit={handleCreate} style={{ display: "grid", gap: 14 }}>
              <div>
                <label className="label">Project Name</label>
                <input
                  className="input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g., Apartment Kitchen Remodel"
                  required
                />
              </div>
              <div>
                <label className="label">Description (optional)</label>
                <input
                  className="input"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Notes on appliances or constraints"
                />
              </div>

              <div>
                <label className="label">Starting Method</label>
                <div className="grid-2">
                  <button
                    type="button"
                    className={`btn ${
                      form.creation_mode === "manual" ? "btn-primary" : ""
                    }`}
                    onClick={() => setForm({ ...form, creation_mode: "manual" })}
                  >
                    <Ruler size={14} /> Manual Dimensions
                  </button>
                  <button
                    type="button"
                    className={`btn ${
                      form.creation_mode === "scan" ? "btn-primary" : ""
                    }`}
                    onClick={() => setForm({ ...form, creation_mode: "scan" })}
                  >
                    <Camera size={14} /> AI Photo / Video Scan
                  </button>
                </div>
              </div>

              {form.creation_mode === "manual" && (
                <>
                  <div className="grid-3">
                    <div>
                      <label className="label">Length (m)</label>
                      <input
                        className="input"
                        type="number"
                        step="0.1"
                        min="2.0"
                        max="15"
                        value={form.length}
                        onChange={(e) => setForm({ ...form, length: e.target.value })}
                      />
                    </div>
                    <div>
                      <label className="label">Width (m)</label>
                      <input
                        className="input"
                        type="number"
                        step="0.1"
                        min="2.0"
                        max="15"
                        value={form.width}
                        onChange={(e) => setForm({ ...form, width: e.target.value })}
                      />
                    </div>
                    <div>
                      <label className="label">Height (m)</label>
                      <input
                        className="input"
                        type="number"
                        step="0.1"
                        min="2.2"
                        max="5"
                        value={form.height}
                        onChange={(e) => setForm({ ...form, height: e.target.value })}
                      />
                    </div>
                  </div>

                  <label
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      fontSize: 13,
                      color: "var(--text-muted)",
                      cursor: "pointer",
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={form.seed_starter_kitchen}
                      onChange={(e) =>
                        setForm({ ...form, seed_starter_kitchen: e.target.checked })
                      }
                    />
                    Include starter kitchen appliances (Sink, Fridge, Stove)
                  </label>
                </>
              )}

              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 6 }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setShowCreate(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={creating}>
                  {creating ? "Creating..." : "Create & Open"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
