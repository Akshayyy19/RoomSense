import { useEffect, useState } from "react";
import { ArrowLeft, Plus, Shield, Trash2, Users, Package } from "lucide-react";
import { api } from "../api";

export default function AdminConsole({ user, onBack }) {
  const [tab, setTab] = useState("catalog");
  const [users, setUsers] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");
  const [newItem, setNewItem] = useState({
    name: "",
    category: "appliance",
    default_width: 0.6,
    default_depth: 0.6,
    default_height: 0.85,
    clearance_front: 0.8,
    shape_type: "cabinet",
    color_hex: "#0d9488",
    description: "",
  });

  async function loadAll() {
    try {
      const [u, c, s] = await Promise.all([
        api.listUsers(),
        api.listCatalog(true),
        api.getAdminStats(),
      ]);
      setUsers(u);
      setCatalog(c);
      setStats(s);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleToggleUserRole(target) {
    const nextRole = target.role === "admin" ? "homeowner" : "admin";
    try {
      const updated = await api.updateUser(target.id, { role: nextRole });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleUserActive(target) {
    try {
      const updated = await api.updateUser(target.id, {
        is_active: !target.is_active,
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateCatalog(e) {
    e.preventDefault();
    setError("");
    try {
      const w = Number(newItem.default_width);
      const d = Number(newItem.default_depth);
      const h = Number(newItem.default_height);
      const created = await api.createCatalogItem({
        ...newItem,
        default_width: w,
        default_depth: d,
        default_height: h,
        min_width: Math.max(0.25, Number((w * 0.6).toFixed(2))),
        max_width: Number((w * 1.8).toFixed(2)),
        min_depth: Math.max(0.25, Number((d * 0.6).toFixed(2))),
        max_depth: Number((d * 1.6).toFixed(2)),
        min_height: Math.max(0.25, Number((h * 0.6).toFixed(2))),
        max_height: Number((h * 1.5).toFixed(2)),
        clearance_front: Number(newItem.clearance_front),
      });
      setCatalog((prev) => [...prev, created]);
      setNewItem({ ...newItem, name: "", description: "" });
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeactivateCatalog(id) {
    try {
      await api.deleteCatalogItem(id);
      setCatalog((prev) =>
        prev.map((c) => (c.id === id ? { ...c, is_active: false } : c))
      );
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="topbar">
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button className="btn btn-sm" onClick={onBack}>
            <ArrowLeft size={14} /> Back to Projects
          </button>
          <div className="brand">
            <Shield size={17} style={{ color: "#2dd4bf" }} />
            <span>Administrator Console</span>
          </div>
        </div>
        <span style={{ fontSize: 13, color: "var(--text-muted)" }}>
          Signed in as {user.name}
        </span>
      </header>

      <main style={{ maxWidth: 1120, width: "100%", margin: "0 auto", padding: 24 }}>
        {stats && (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
              gap: 12,
              marginBottom: 20,
            }}
          >
            {[
              ["Total Users", stats.total_users],
              ["Projects", stats.total_projects],
              ["Design Versions", stats.total_versions],
              ["Room Scans", stats.total_scans],
              ["Active Catalog Items", stats.active_catalog_items],
            ].map(([label, val]) => (
              <div key={label} className="card" style={{ padding: 14 }}>
                <div className="label">{label}</div>
                <div style={{ fontSize: 24, fontWeight: 700, color: "#5eead4" }}>
                  {val}
                </div>
              </div>
            ))}
          </div>
        )}

        {error && (
          <div
            className="card"
            style={{
              marginBottom: 14,
              background: "var(--danger-soft)",
              color: "#fecaca",
            }}
          >
            {error}
          </div>
        )}

        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <button
            className={`btn ${tab === "catalog" ? "btn-primary" : ""}`}
            onClick={() => setTab("catalog")}
          >
            <Package size={15} /> Furniture Catalogue ({catalog.length})
          </button>
          <button
            className={`btn ${tab === "users" ? "btn-primary" : ""}`}
            onClick={() => setTab("users")}
          >
            <Users size={15} /> Users ({users.length})
          </button>
        </div>

        {tab === "catalog" ? (
          <div style={{ display: "grid", gridTemplateColumns: "340px 1fr", gap: 18 }}>
            <form
              className="card"
              onSubmit={handleCreateCatalog}
              style={{ display: "grid", gap: 10, alignSelf: "start" }}
            >
              <h3 style={{ margin: 0 }}>Add Catalogue Item</h3>
              <div>
                <label className="label">Item Name</label>
                <input
                  className="input"
                  value={newItem.name}
                  onChange={(e) => setNewItem({ ...newItem, name: e.target.value })}
                  placeholder="e.g., Dishwasher"
                  required
                />
              </div>
              <div className="grid-2">
                <div>
                  <label className="label">Category</label>
                  <select
                    className="select"
                    value={newItem.category}
                    onChange={(e) =>
                      setNewItem({ ...newItem, category: e.target.value })
                    }
                  >
                    <option value="appliance">Appliance</option>
                    <option value="cabinet">Cabinet</option>
                    <option value="storage">Storage</option>
                    <option value="fixture">Fixture</option>
                    <option value="dining">Dining</option>
                  </select>
                </div>
                <div>
                  <label className="label">3D Shape</label>
                  <select
                    className="select"
                    value={newItem.shape_type}
                    onChange={(e) =>
                      setNewItem({ ...newItem, shape_type: e.target.value })
                    }
                  >
                    <option value="cabinet">Cabinet</option>
                    <option value="fridge">Fridge</option>
                    <option value="stove">Stove</option>
                    <option value="sink">Sink</option>
                    <option value="island">Island</option>
                    <option value="rack">Rack</option>
                    <option value="table">Table</option>
                    <option value="chair">Chair</option>
                  </select>
                </div>
              </div>
              <div className="grid-3">
                <div>
                  <label className="label">Width (m)</label>
                  <input
                    className="input"
                    type="number"
                    step="0.05"
                    value={newItem.default_width}
                    onChange={(e) =>
                      setNewItem({ ...newItem, default_width: e.target.value })
                    }
                  />
                </div>
                <div>
                  <label className="label">Depth (m)</label>
                  <input
                    className="input"
                    type="number"
                    step="0.05"
                    value={newItem.default_depth}
                    onChange={(e) =>
                      setNewItem({ ...newItem, default_depth: e.target.value })
                    }
                  />
                </div>
                <div>
                  <label className="label">Height (m)</label>
                  <input
                    className="input"
                    type="number"
                    step="0.05"
                    value={newItem.default_height}
                    onChange={(e) =>
                      setNewItem({ ...newItem, default_height: e.target.value })
                    }
                  />
                </div>
              </div>
              <div className="grid-2">
                <div>
                  <label className="label">Front Clearance (m)</label>
                  <input
                    className="input"
                    type="number"
                    step="0.05"
                    value={newItem.clearance_front}
                    onChange={(e) =>
                      setNewItem({ ...newItem, clearance_front: e.target.value })
                    }
                  />
                </div>
                <div>
                  <label className="label">Color</label>
                  <input
                    className="input"
                    type="color"
                    value={newItem.color_hex}
                    onChange={(e) =>
                      setNewItem({ ...newItem, color_hex: e.target.value })
                    }
                    style={{ height: 36, padding: 2 }}
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary">
                <Plus size={14} /> Add to Catalogue
              </button>
            </form>

            <div className="card" style={{ display: "grid", gap: 10 }}>
              <h3 style={{ margin: 0 }}>Catalogue Items</h3>
              {catalog.map((c) => (
                <div
                  key={c.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: 10,
                    borderRadius: 8,
                    background: "#0e151f",
                    border: "1px solid var(--border)",
                    opacity: c.is_active ? 1 : 0.5,
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      {c.name}{" "}
                      <span className="badge badge-teal">{c.category}</span>
                      {!c.is_active && (
                        <span className="badge badge-danger" style={{ marginLeft: 6 }}>
                          Inactive
                        </span>
                      )}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 3 }}>
                      {c.default_width}m × {c.default_depth}m × {c.default_height}m · Front
                      clearance: {c.clearance_front}m
                    </div>
                  </div>
                  {c.is_active && (
                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDeactivateCatalog(c.id)}
                    >
                      <Trash2 size={13} /> Deactivate
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="card" style={{ display: "grid", gap: 10 }}>
            <h3 style={{ margin: 0 }}>Registered Accounts</h3>
            {users.map((u) => (
              <div
                key={u.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: 10,
                  borderRadius: 8,
                  background: "#0e151f",
                  border: "1px solid var(--border)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>
                    {u.name}{" "}
                    <span className="badge badge-teal">{u.role}</span>{" "}
                    {!u.is_active && (
                      <span className="badge badge-danger">Disabled</span>
                    )}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    {u.email}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    className="btn btn-sm"
                    onClick={() => handleToggleUserRole(u)}
                  >
                    Switch Role
                  </button>
                  {u.id !== user.id && (
                    <button
                      className={`btn btn-sm ${u.is_active ? "btn-danger" : "btn-primary"}`}
                      onClick={() => handleToggleUserActive(u)}
                    >
                      {u.is_active ? "Disable" : "Enable"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
