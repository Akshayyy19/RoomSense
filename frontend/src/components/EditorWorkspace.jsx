import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Box,
  Camera,
  CheckCircle2,
  Copy,
  Eye,
  GitCompare,
  Grid as GridIcon,
  History,
  Lock,
  Plus,
  RotateCw,
  Ruler,
  Save,
  Sparkles,
  Trash2,
  Unlock,
  Wand2,
} from "lucide-react";
import { api } from "../api";
import RoomScene3D from "./RoomScene3D";
import ScanCalibrationPanel from "./ScanCalibrationPanel";
import VersionCompareModal from "./VersionCompareModal";

let uidCounter = 1;
const nextUid = () => `item-${Date.now()}-${uidCounter++}`;

function toEditableItems(apiItems) {
  return (apiItems || []).map((it) => ({
    ...it,
    _uid: it.id ? `db-${it.id}` : nextUid(),
  }));
}

export default function EditorWorkspace({
  projectId,
  initialLeftTab = "catalog",
  onBack,
}) {
  const [project, setProject] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [room, setRoom] = useState(null);
  const [openings, setOpenings] = useState([]);
  const [items, setItems] = useState([]);
  const [selectedUid, setSelectedUid] = useState(null);

  const [leftTab, setLeftTab] = useState(initialLeftTab);
  const [rightTab, setRightTab] = useState("inspector");
  const [cameraPreset, setCameraPreset] = useState("perspective");
  const [showGrid, setShowGrid] = useState(true);
  const [showClearance, setShowClearance] = useState(true);
  const [showPointCloud, setShowPointCloud] = useState(false);
  const [pointCloudData, setPointCloudData] = useState(null);

  const [validation, setValidation] = useState(null);
  const [validating, setValidating] = useState(false);
  const [optimizing, setOptimizing] = useState(false);
  const [optResult, setOptResult] = useState(null);
  const [previewBackup, setPreviewBackup] = useState(null);

  const [versionName, setVersionName] = useState("");
  const [savingVersion, setSavingVersion] = useState(false);
  const [savingRoom, setSavingRoom] = useState(false);
  const [showCompare, setShowCompare] = useState(false);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  const catalogMap = useMemo(() => {
    const m = {};
    for (const c of catalog) m[c.id] = c;
    return m;
  }, [catalog]);

  const loadWorkspace = useCallback(async () => {
    try {
      const [projData, catData] = await Promise.all([
        api.getProject(projectId),
        api.listCatalog(),
      ]);
      setProject(projData);
      setCatalog(catData);
      setRoom(projData.room);
      setOpenings(projData.room?.openings || []);

      const activeVer =
        projData.versions.find((v) => v.id === projData.active_version_id) ||
        projData.versions[0];
      if (activeVer) {
        setItems(toEditableItems(activeVer.items));
      }

      if (projData.latest_scan_job?.point_cloud_url) {
        try {
          const pc = await api.getPointCloud(
            projData.id,
            projData.latest_scan_job.id
          );
          setPointCloudData(pc);
        } catch {
          // optional
        }
      }
    } catch (err) {
      setError(err.message);
    }
  }, [projectId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  // Live debounced design validation (Module 4)
  useEffect(() => {
    if (!project || !room) return;
    const timer = setTimeout(async () => {
      setValidating(true);
      try {
        const payload = items.map(({ _uid, ...rest }) => rest);
        const res = await api.validateLayout(project.id, payload);
        setValidation(res);
      } catch (err) {
        console.error(err);
      } finally {
        setValidating(false);
      }
    }, 280);
    return () => clearTimeout(timer);
  }, [items, project, room]);

  const flaggedIds = useMemo(() => {
    const s = new Set();
    for (const w of validation?.warnings || []) {
      for (const id of w.affected_item_ids || []) s.add(id);
      for (const lbl of w.affected_labels || []) s.add(lbl);
    }
    return s;
  }, [validation]);

  const selectedItem = useMemo(
    () => items.find((i) => i._uid === selectedUid) || null,
    [items, selectedUid]
  );

  function addCatalogItem(cat) {
    const newItem = {
      _uid: nextUid(),
      catalog_item_id: cat.id,
      label: cat.name,
      x: 0,
      y: cat.wall_mounted ? cat.mount_height : 0,
      z: 0,
      rotation_y: 0,
      width: cat.default_width,
      depth: cat.default_depth,
      height: cat.default_height,
      is_fixed: false,
      color_hex: cat.color_hex,
    };
    setItems((prev) => [...prev, newItem]);
    setSelectedUid(newItem._uid);
    notify(`Added ${cat.name}`);
  }

  function updateItemField(uid, patch) {
    setItems((prev) =>
      prev.map((it) => (it._uid === uid ? { ...it, ...patch } : it))
    );
  }

  function duplicateSelected() {
    if (!selectedItem) return;
    const clone = {
      ...selectedItem,
      id: null,
      _uid: nextUid(),
      label: `${selectedItem.label} Copy`,
      x: Number((selectedItem.x + 0.35).toFixed(2)),
      z: Number((selectedItem.z + 0.35).toFixed(2)),
      is_fixed: false,
    };
    setItems((prev) => [...prev, clone]);
    setSelectedUid(clone._uid);
  }

  function deleteSelected() {
    if (!selectedItem) return;
    setItems((prev) => prev.filter((it) => it._uid !== selectedItem._uid));
    setSelectedUid(null);
  }

  async function handleSaveRoom(e) {
    e.preventDefault();
    setSavingRoom(true);
    setError("");
    try {
      const updatedRoom = await api.updateRoom(project.id, {
        length: Number(room.length),
        width: Number(room.width),
        height: Number(room.height),
        wall_thickness: Number(room.wall_thickness || 0.15),
        floor_material: room.floor_material,
        wall_color: room.wall_color,
        openings: openings.map((o) => ({
          opening_type: o.opening_type,
          wall: o.wall,
          offset_along_wall: Number(o.offset_along_wall),
          width: Number(o.width),
          height: Number(o.height),
          sill_height: Number(o.sill_height || 0),
          swing_direction: o.swing_direction || "inward",
          clearance_depth: Number(o.clearance_depth || 0.95),
          label: o.label || "",
        })),
      });
      setRoom(updatedRoom);
      setOpenings(updatedRoom.openings || []);
      notify("Room dimensions and openings updated.");
      // Trigger validation refresh cleanly
      const payload = items.map(({ _uid, ...rest }) => rest);
      const val = await api.validateLayout(project.id, payload);
      setValidation(val);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingRoom(false);
    }
  }

  async function handleOptimize() {
    setOptimizing(true);
    setError("");
    setPreviewBackup(null);
    try {
      const payload = items.map(({ _uid, ...rest }) => rest);
      const res = await api.optimizeLayout(project.id, payload, 450, 3);
      setOptResult(res);
      setRightTab("optimize");
    } catch (err) {
      setError(err.message);
    } finally {
      setOptimizing(false);
    }
  }

  function previewSuggestion(sug) {
    if (!previewBackup) {
      setPreviewBackup(items);
    }
    setItems(toEditableItems(sug.items));
    notify(`Previewing "${sug.name}" (Score ${sug.layout_score})`);
  }

  function revertPreview() {
    if (previewBackup) {
      setItems(previewBackup);
      setPreviewBackup(null);
      notify("Reverted to your layout before preview.");
    }
  }

  async function applyAndSaveSuggestion(sug) {
    const nextItems = toEditableItems(sug.items);
    setItems(nextItems);
    setPreviewBackup(null);
    try {
      const saved = await api.saveVersion(project.id, {
        name: sug.name,
        notes: `AI Simulated Annealing suggestion (${sug.score_delta >= 0 ? "+" : ""}${sug.score_delta} pts).`,
        source: "optimization",
        explanation: sug.reasons.join(" "),
        items: nextItems.map(({ _uid, ...rest }) => rest),
      });
      await loadWorkspace();
      notify(`Saved v${saved.version_number}: ${saved.name}`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveVersion(e) {
    e.preventDefault();
    setSavingVersion(true);
    setError("");
    try {
      const saved = await api.saveVersion(project.id, {
        name:
          versionName.trim() ||
          `Design v${(project.versions?.length || 0) + 1}`,
        notes: "Saved from 3D editor.",
        source: "manual",
        items: items.map(({ _uid, ...rest }) => rest),
      });
      setVersionName("");
      setPreviewBackup(null);
      await loadWorkspace();
      notify(`Saved Version v${saved.version_number}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingVersion(false);
    }
  }

  function loadVersionIntoEditor(ver) {
    setItems(toEditableItems(ver.items));
    setSelectedUid(null);
    setPreviewBackup(null);
    notify(`Loaded v${ver.version_number}: ${ver.name}`);
  }

  if (!project || !room) {
    return (
      <div style={{ padding: 40, color: "var(--text-muted)" }}>
        {error ? `Error: ${error}` : "Loading RoomSense 3D Studio..."}
      </div>
    );
  }

  const scoreVal = validation?.layout_score ?? 0;
  const warnings = validation?.warnings || [];

  return (
    <div className="workspace-shell">
      <header className="topbar">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <button className="btn btn-sm" onClick={onBack}>
            <ArrowLeft size={14} /> Projects
          </button>
          <div style={{ fontWeight: 700, fontSize: 15 }}>{project.name}</div>
          <span className="badge badge-teal">
            {room.length}m × {room.width}m × {room.height}m
          </span>
          {room.calibration_status === "calibrated" && (
            <span className="badge badge-ok">Calibrated Scan</span>
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {toast && (
            <span className="badge badge-ok" style={{ padding: "5px 10px" }}>
              {toast}
            </span>
          )}
          <button
            className="btn btn-primary btn-sm"
            onClick={handleOptimize}
            disabled={optimizing}
          >
            <Wand2 size={14} />
            {optimizing ? "Optimizing..." : "AI Optimize Layout"}
          </button>
          <button
            className="btn btn-sm"
            onClick={() => setRightTab("versions")}
          >
            <Save size={14} /> Save Version
          </button>
        </div>
      </header>

      {error && (
        <div
          style={{
            padding: "8px 16px",
            background: "var(--danger-soft)",
            color: "#fecaca",
            fontSize: 12,
            borderBottom: "1px solid rgba(239,68,68,0.4)",
          }}
        >
          {error}
        </div>
      )}

      <div className="workspace-body">
        {/* LEFT SIDEBAR: Catalog / Room & Openings / Scanning */}
        <aside className="side-panel">
          <div className="panel-tabs">
            <button
              className={`panel-tab ${leftTab === "catalog" ? "active" : ""}`}
              onClick={() => setLeftTab("catalog")}
            >
              <Box size={13} /> Catalogue
            </button>
            <button
              className={`panel-tab ${leftTab === "room" ? "active" : ""}`}
              onClick={() => setLeftTab("room")}
            >
              <Ruler size={13} /> Room
            </button>
            <button
              className={`panel-tab ${leftTab === "scan" ? "active" : ""}`}
              onClick={() => setLeftTab("scan")}
            >
              <Camera size={13} /> AI Scan
            </button>
          </div>

          <div className="panel-scroll">
            {leftTab === "catalog" && (
              <div style={{ display: "grid", gap: 8 }}>
                <div className="label">Add Kitchen Items ({catalog.length})</div>
                {catalog.map((cat) => (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => addCatalogItem(cat)}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      textAlign: "left",
                      padding: "10px 11px",
                      borderRadius: 9,
                      border: "1px solid var(--border)",
                      background: "var(--bg-panel)",
                      cursor: "pointer",
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600 }}>
                        {cat.name}
                      </div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                        {cat.default_width}m × {cat.default_depth}m ×{" "}
                        {cat.default_height}m
                      </div>
                    </div>
                    <Plus size={15} style={{ color: "#2dd4bf" }} />
                  </button>
                ))}
              </div>
            )}

            {leftTab === "room" && (
              <form onSubmit={handleSaveRoom} style={{ display: "grid", gap: 12 }}>
                <div className="label">Rectangular Room Dimensions</div>
                <div className="grid-3">
                  <div>
                    <label className="label">Length (m)</label>
                    <input
                      className="input"
                      type="number"
                      step="0.1"
                      min="1.8"
                      max="20"
                      value={room.length}
                      onChange={(e) =>
                        setRoom({ ...room, length: Number(e.target.value) })
                      }
                    />
                  </div>
                  <div>
                    <label className="label">Width (m)</label>
                    <input
                      className="input"
                      type="number"
                      step="0.1"
                      min="1.8"
                      max="20"
                      value={room.width}
                      onChange={(e) =>
                        setRoom({ ...room, width: Number(e.target.value) })
                      }
                    />
                  </div>
                  <div>
                    <label className="label">Height (m)</label>
                    <input
                      className="input"
                      type="number"
                      step="0.1"
                      min="2.0"
                      max="6"
                      value={room.height}
                      onChange={(e) =>
                        setRoom({ ...room, height: Number(e.target.value) })
                      }
                    />
                  </div>
                </div>

                <div>
                  <label className="label">Floor Finish</label>
                  <select
                    className="select"
                    value={room.floor_material}
                    onChange={(e) =>
                      setRoom({ ...room, floor_material: e.target.value })
                    }
                  >
                    <option value="light_oak">Light Oak Wood</option>
                    <option value="warm_tile">Ceramic Tile</option>
                    <option value="slate_stone">Dark Slate</option>
                  </select>
                </div>

                <div
                  style={{
                    borderTop: "1px solid var(--border)",
                    paddingTop: 10,
                    display: "grid",
                    gap: 8,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <span className="label" style={{ margin: 0 }}>
                      Doors & Windows ({openings.length})
                    </span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() =>
                        setOpenings((prev) => [
                          ...prev,
                          {
                            opening_type: "window",
                            wall: "east",
                            offset_along_wall: 0.6,
                            width: 1.0,
                            height: 1.1,
                            sill_height: 0.95,
                            swing_direction: "sliding",
                            clearance_depth: 0.45,
                            label: "New Window",
                          },
                        ])
                      }
                    >
                      <Plus size={12} /> Add Opening
                    </button>
                  </div>

                  {openings.map((op, idx) => (
                    <div
                      key={idx}
                      className="card"
                      style={{ padding: 10, display: "grid", gap: 6 }}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                        }}
                      >
                        <select
                          className="select"
                          style={{ width: "auto", padding: "3px 6px", fontSize: 12 }}
                          value={op.opening_type}
                          onChange={(e) => {
                            const next = [...openings];
                            next[idx] = {
                              ...op,
                              opening_type: e.target.value,
                              sill_height: e.target.value === "door" ? 0 : 0.95,
                              height: e.target.value === "door" ? 2.1 : 1.15,
                              clearance_depth: e.target.value === "door" ? 0.95 : 0.45,
                            };
                            setOpenings(next);
                          }}
                        >
                          <option value="door">Door</option>
                          <option value="window">Window</option>
                        </select>

                        <select
                          className="select"
                          style={{ width: "auto", padding: "3px 6px", fontSize: 12 }}
                          value={op.wall}
                          onChange={(e) => {
                            const next = [...openings];
                            next[idx] = { ...op, wall: e.target.value };
                            setOpenings(next);
                          }}
                        >
                          <option value="north">North Wall</option>
                          <option value="south">South Wall</option>
                          <option value="east">East Wall</option>
                          <option value="west">West Wall</option>
                        </select>

                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() =>
                            setOpenings((prev) => prev.filter((_, i) => i !== idx))
                          }
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>

                      <div className="grid-3">
                        <div>
                          <label className="label">Offset</label>
                          <input
                            className="input"
                            type="number"
                            step="0.1"
                            min="0"
                            value={op.offset_along_wall}
                            onChange={(e) => {
                              const next = [...openings];
                              next[idx] = {
                                ...op,
                                offset_along_wall: Number(e.target.value),
                              };
                              setOpenings(next);
                            }}
                          />
                        </div>
                        <div>
                          <label className="label">Width</label>
                          <input
                            className="input"
                            type="number"
                            step="0.05"
                            min="0.4"
                            value={op.width}
                            onChange={(e) => {
                              const next = [...openings];
                              next[idx] = { ...op, width: Number(e.target.value) };
                              setOpenings(next);
                            }}
                          />
                        </div>
                        <div>
                          <label className="label">Sill (m)</label>
                          <input
                            className="input"
                            type="number"
                            step="0.05"
                            min="0"
                            value={op.sill_height || 0}
                            onChange={(e) => {
                              const next = [...openings];
                              next[idx] = {
                                ...op,
                                sill_height: Number(e.target.value),
                              };
                              setOpenings(next);
                            }}
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                <button type="submit" className="btn btn-primary" disabled={savingRoom}>
                  {savingRoom ? "Applying..." : "Apply Room Geometry"}
                </button>
              </form>
            )}

            {leftTab === "scan" && (
              <ScanCalibrationPanel
                project={project}
                onPointCloudLoaded={(pc) => {
                  setPointCloudData(pc);
                  setShowPointCloud(true);
                }}
                onCalibrated={async () => {
                  await loadWorkspace();
                  setShowPointCloud(true);
                  notify("Scan calibrated and converted to editable 3D room!");
                }}
              />
            )}
          </div>
        </aside>

        {/* CENTER: Interactive Three.js 3D Viewport */}
        <section className="viewport-wrap">
          <div className="viewport-hud-top">
            <div className="hud-pill-group">
              {[
                ["perspective", "3D Orbit"],
                ["top", "Top View"],
                ["front", "North Elevation"],
              ].map(([id, lbl]) => (
                <button
                  key={id}
                  className={`btn btn-sm ${
                    cameraPreset === id ? "btn-primary" : ""
                  }`}
                  onClick={() => setCameraPreset(id)}
                >
                  {lbl}
                </button>
              ))}
              <button
                className={`btn btn-sm ${showGrid ? "btn-primary" : ""}`}
                onClick={() => setShowGrid((v) => !v)}
              >
                <GridIcon size={13} /> Grid
              </button>
              <button
                className={`btn btn-sm ${showClearance ? "btn-primary" : ""}`}
                onClick={() => setShowClearance((v) => !v)}
              >
                <Eye size={13} /> Clearance
              </button>
              {pointCloudData && (
                <button
                  className={`btn btn-sm ${showPointCloud ? "btn-primary" : ""}`}
                  onClick={() => setShowPointCloud((v) => !v)}
                >
                  <Camera size={13} /> 3D Scan Cloud
                </button>
              )}
            </div>

            <div className="hud-pill-group" style={{ alignItems: "center", gap: 8 }}>
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                {validating ? "Checking..." : "Layout Score"}
              </span>
              <span
                className={`badge ${
                  scoreVal >= 85
                    ? "badge-ok"
                    : scoreVal >= 65
                    ? "badge-warn"
                    : "badge-danger"
                }`}
                style={{ fontSize: 13, padding: "4px 10px" }}
              >
                {scoreVal} / 100
              </span>
              {warnings.length === 0 ? (
                <span className="badge badge-ok">
                  <CheckCircle2 size={12} /> No Warnings
                </span>
              ) : (
                <span className="badge badge-danger">
                  <AlertTriangle size={12} /> {warnings.length} Warning(s)
                </span>
              )}
            </div>
          </div>

          <RoomScene3D
            room={room}
            openings={openings}
            items={items}
            catalogMap={catalogMap}
            selectedUid={selectedUid}
            flaggedIds={flaggedIds}
            cameraPreset={cameraPreset}
            showGrid={showGrid}
            showClearance={showClearance}
            showPointCloud={showPointCloud}
            pointCloudData={pointCloudData}
            onSelectItem={setSelectedUid}
            onMoveItem={(uid, x, z) => updateItemField(uid, { x, z })}
          />

          <div className="viewport-hud-bottom">
            <div
              className="hud-pill-group"
              style={{ fontSize: 12, color: "var(--text-muted)", padding: "6px 10px" }}
            >
              Drag unlocked items across floor · Orbit with mouse · Scroll to zoom
            </div>

            {selectedItem && (
              <div className="hud-pill-group">
                <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 6px" }}>
                  {selectedItem.label}
                </span>
                <button
                  className="btn btn-sm"
                  onClick={() =>
                    updateItemField(selectedItem._uid, {
                      rotation_y: Number(
                        ((selectedItem.rotation_y || 0) + Math.PI / 2).toFixed(4)
                      ),
                    })
                  }
                >
                  <RotateCw size={13} /> Rotate 90°
                </button>
                <button
                  className={`btn btn-sm ${
                    selectedItem.is_fixed ? "btn-primary" : ""
                  }`}
                  onClick={() =>
                    updateItemField(selectedItem._uid, {
                      is_fixed: !selectedItem.is_fixed,
                    })
                  }
                >
                  {selectedItem.is_fixed ? (
                    <>
                      <Lock size={13} /> Pinned
                    </>
                  ) : (
                    <>
                      <Unlock size={13} /> Pin Fixed
                    </>
                  )}
                </button>
                <button className="btn btn-sm" onClick={duplicateSelected}>
                  <Copy size={13} /> Duplicate
                </button>
                <button className="btn btn-danger btn-sm" onClick={deleteSelected}>
                  <Trash2 size={13} /> Delete
                </button>
              </div>
            )}
          </div>
        </section>

        {/* RIGHT SIDEBAR: Inspector & Warnings / AI Optimize / Versions */}
        <aside className="side-panel side-panel-right">
          <div className="panel-tabs">
            <button
              className={`panel-tab ${rightTab === "inspector" ? "active" : ""}`}
              onClick={() => setRightTab("inspector")}
            >
              <AlertTriangle size={13} /> Check ({warnings.length})
            </button>
            <button
              className={`panel-tab ${rightTab === "optimize" ? "active" : ""}`}
              onClick={() => setRightTab("optimize")}
            >
              <Sparkles size={13} /> AI Engine
            </button>
            <button
              className={`panel-tab ${rightTab === "versions" ? "active" : ""}`}
              onClick={() => setRightTab("versions")}
            >
              <History size={13} /> Versions ({project.versions?.length || 0})
            </button>
          </div>

          <div className="panel-scroll">
            {rightTab === "inspector" && (
              <div style={{ display: "grid", gap: 14 }}>
                {selectedItem ? (
                  <div className="card" style={{ padding: 12, display: "grid", gap: 8 }}>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                      }}
                    >
                      <strong style={{ fontSize: 13 }}>Selected Object</strong>
                      <span className="badge badge-teal">
                        {selectedItem.is_fixed ? "Fixed" : "Movable"}
                      </span>
                    </div>
                    <div>
                      <label className="label">Label</label>
                      <input
                        className="input"
                        value={selectedItem.label}
                        onChange={(e) =>
                          updateItemField(selectedItem._uid, {
                            label: e.target.value,
                          })
                        }
                      />
                    </div>
                    <div className="grid-3">
                      <div>
                        <label className="label">X (m)</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          value={selectedItem.x}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              x: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                      <div>
                        <label className="label">Z (m)</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          value={selectedItem.z}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              z: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                      <div>
                        <label className="label">Elevation Y</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          value={selectedItem.y || 0}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              y: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                    </div>
                    <div className="grid-3">
                      <div>
                        <label className="label">Width</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          min="0.2"
                          value={selectedItem.width}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              width: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                      <div>
                        <label className="label">Depth</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          min="0.2"
                          value={selectedItem.depth}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              depth: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                      <div>
                        <label className="label">Height</label>
                        <input
                          className="input"
                          type="number"
                          step="0.05"
                          min="0.2"
                          value={selectedItem.height}
                          onChange={(e) =>
                            updateItemField(selectedItem._uid, {
                              height: Number(e.target.value),
                            })
                          }
                        />
                      </div>
                    </div>
                  </div>
                ) : (
                  <div
                    style={{
                      padding: 10,
                      borderRadius: 8,
                      border: "1px dashed var(--border)",
                      fontSize: 12,
                      color: "var(--text-muted)",
                    }}
                  >
                    Click any object in the 3D scene to edit position, size,
                    rotation, or pin it fixed before AI optimization.
                  </div>
                )}

                {validation?.score_breakdown && (
                  <div className="card" style={{ padding: 12, display: "grid", gap: 6 }}>
                    <div className="label">Score Breakdown</div>
                    {[
                      ["Collisions & Walls", validation.score_breakdown.collision_score],
                      ["Door & Window Access", validation.score_breakdown.opening_access_score],
                      ["Walking & Clearance", validation.score_breakdown.clearance_score],
                      ["Kitchen Ergonomics", validation.score_breakdown.ergonomics_score],
                      ["Space Efficiency", validation.score_breakdown.space_efficiency_score],
                    ].map(([lbl, val]) => (
                      <div key={lbl} style={{ display: "grid", gap: 3 }}>
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            fontSize: 12,
                          }}
                        >
                          <span style={{ color: "var(--text-muted)" }}>{lbl}</span>
                          <span>{val}</span>
                        </div>
                        <div
                          style={{
                            height: 5,
                            borderRadius: 999,
                            background: "#0c131c",
                            overflow: "hidden",
                          }}
                        >
                          <div
                            style={{
                              width: `${val}%`,
                              height: "100%",
                              background:
                                val >= 80
                                  ? "var(--ok)"
                                  : val >= 55
                                  ? "var(--warn)"
                                  : "var(--danger)",
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div style={{ display: "grid", gap: 8 }}>
                  <div className="label">
                    Module 4: Validation Warnings ({warnings.length})
                  </div>
                  {warnings.length === 0 ? (
                    <div
                      className="card"
                      style={{
                        padding: 12,
                        background: "var(--ok-soft)",
                        borderColor: "rgba(34,197,94,0.3)",
                        fontSize: 12,
                        color: "#bbf7d0",
                      }}
                    >
                      All collision, opening obstruction, and walking clearance
                      checks pass.
                    </div>
                  ) : (
                    warnings.map((w, idx) => (
                      <div
                        key={idx}
                        onClick={() => {
                          const target = items.find(
                            (it) =>
                              w.affected_labels?.includes(it.label) ||
                              w.affected_item_ids?.includes(it.id)
                          );
                          if (target) setSelectedUid(target._uid);
                        }}
                        style={{
                          padding: 10,
                          borderRadius: 8,
                          cursor: "pointer",
                          background:
                            w.severity === "error"
                              ? "var(--danger-soft)"
                              : "var(--warn-soft)",
                          border: `1px solid ${
                            w.severity === "error"
                              ? "rgba(239,68,68,0.4)"
                              : "rgba(245,158,11,0.4)"
                          }`,
                          fontSize: 12,
                        }}
                      >
                        <div style={{ fontWeight: 700, marginBottom: 3 }}>
                          {w.code.replace(/_/g, " ")}
                        </div>
                        <div style={{ color: "#e2e8f0" }}>{w.message}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {rightTab === "optimize" && (
              <div style={{ display: "grid", gap: 12 }}>
                <button
                  className="btn btn-primary"
                  onClick={handleOptimize}
                  disabled={optimizing}
                >
                  <Wand2 size={14} />
                  {optimizing
                    ? "Running Simulated Annealing..."
                    : "Generate Alternative Layouts"}
                </button>

                {previewBackup && (
                  <button className="btn btn-danger btn-sm" onClick={revertPreview}>
                    Revert Preview to My Layout
                  </button>
                )}

                {!optResult ? (
                  <div style={{ fontSize: 12, color: "var(--text-muted)", lineHeight: 1.5 }}>
                    Click <strong>Generate Alternative Layouts</strong> to run
                    Simulated Annealing optimization. Pinned items remain locked
                    while movable items are rearranged for higher collision,
                    access, clearance, and work-triangle scores.
                  </div>
                ) : (
                  <div style={{ display: "grid", gap: 10 }}>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                      Baseline score: <strong>{optResult.baseline_score}</strong>
                    </div>
                    {optResult.suggestions.map((sug) => (
                      <div
                        key={sug.rank}
                        className="card"
                        style={{ padding: 12, display: "grid", gap: 8 }}
                      >
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                          }}
                        >
                          <strong style={{ fontSize: 13 }}>
                            #{sug.rank} {sug.name}
                          </strong>
                          <span
                            className={`badge ${
                              sug.score_delta >= 0 ? "badge-ok" : "badge-warn"
                            }`}
                          >
                            {sug.layout_score} ({sug.score_delta >= 0 ? "+" : ""}
                            {sug.score_delta})
                          </span>
                        </div>
                        <ul
                          style={{
                            margin: "0 0 0 16px",
                            padding: 0,
                            fontSize: 12,
                            color: "#cbd5e1",
                          }}
                        >
                          {sug.reasons.map((r, i) => (
                            <li key={i} style={{ marginBottom: 3 }}>
                              {r}
                            </li>
                          ))}
                        </ul>
                        <div className="grid-2">
                          <button
                            className="btn btn-sm"
                            onClick={() => previewSuggestion(sug)}
                          >
                            <Eye size={13} /> Preview 3D
                          </button>
                          <button
                            className="btn btn-primary btn-sm"
                            onClick={() => applyAndSaveSuggestion(sug)}
                          >
                            <Save size={13} /> Apply & Save
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {rightTab === "versions" && (
              <div style={{ display: "grid", gap: 12 }}>
                <form
                  onSubmit={handleSaveVersion}
                  className="card"
                  style={{ padding: 12, display: "grid", gap: 8 }}
                >
                  <label className="label">Save Current Design Snapshot</label>
                  <input
                    className="input"
                    value={versionName}
                    onChange={(e) => setVersionName(e.target.value)}
                    placeholder="e.g., L-Shape Counter Option"
                  />
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={savingVersion}
                  >
                    <Save size={14} />{" "}
                    {savingVersion ? "Saving..." : "Save as New Version"}
                  </button>
                </form>

                {project.versions?.length >= 2 && (
                  <button
                    className="btn btn-sm"
                    onClick={() => setShowCompare(true)}
                  >
                    <GitCompare size={14} /> Compare Versions Side-by-Side
                  </button>
                )}

                <div style={{ display: "grid", gap: 8 }}>
                  <div className="label">Saved Versions</div>
                  {(project.versions || []).map((v) => (
                    <div
                      key={v.id}
                      className="card"
                      style={{ padding: 10, display: "grid", gap: 6 }}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                        }}
                      >
                        <strong style={{ fontSize: 13 }}>
                          v{v.version_number} · {v.name}
                        </strong>
                        <span className="badge badge-teal">
                          {v.layout_score}/100
                        </span>
                      </div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                        {v.source} · {v.items.length} items ·{" "}
                        {v.warnings_json.length} warning(s)
                      </div>
                      <button
                        className="btn btn-sm"
                        onClick={() => loadVersionIntoEditor(v)}
                      >
                        Load into 3D Editor
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </aside>
      </div>

      {showCompare && (
        <VersionCompareModal
          projectId={project.id}
          versions={project.versions}
          onClose={() => setShowCompare(false)}
        />
      )}
    </div>
  );
}
