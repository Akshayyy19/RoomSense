import { useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Loader2,
  Ruler,
  Upload,
  Sparkles,
} from "lucide-react";
import { api, getStoredToken } from "../api";

export default function ScanCalibrationPanel({
  project,
  onCalibrated,
  onPointCloudLoaded,
}) {
  const [files, setFiles] = useState([]);
  const [job, setJob] = useState(project.latest_scan_job || null);
  const [uploading, setUploading] = useState(false);
  const [calibrating, setCalibrating] = useState(false);
  const [error, setError] = useState("");
  const [refWall, setRefWall] = useState("north");
  const [knownLength, setKnownLength] = useState("4.50");
  const [checkActualWidth, setCheckActualWidth] = useState("");
  const [applyObjects, setApplyObjects] = useState(true);
  const [calResult, setCalResult] = useState(null);

  const token = getStoredToken();

  useEffect(() => {
    if (!job || ["awaiting_calibration", "completed", "failed"].includes(job.status)) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const updated = await api.getScanJob(project.id, job.id);
        setJob(updated);
        if (updated.point_cloud_url) {
          const pc = await api.getPointCloud(project.id, updated.id);
          onPointCloudLoaded(pc);
        }
      } catch (err) {
        setError(err.message);
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [job, project.id, onPointCloudLoaded]);

  async function handleUpload(e) {
    e.preventDefault();
    if (!files.length) return;
    setUploading(true);
    setError("");
    setCalResult(null);
    try {
      const createdJob = await api.uploadScanMedia(project.id, files);
      setJob(createdJob);
      // Poll once immediately in case fast image processing finished
      setTimeout(async () => {
        try {
          const refreshed = await api.getScanJob(project.id, createdJob.id);
          setJob(refreshed);
          if (refreshed.point_cloud_url) {
            const pc = await api.getPointCloud(project.id, refreshed.id);
            onPointCloudLoaded(pc);
          }
        } catch {
          // polling effect will pick up
        }
      }, 650);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleCalibrate(e) {
    e.preventDefault();
    if (!job) return;
    setCalibrating(true);
    setError("");
    try {
      const res = await api.calibrateScan(project.id, job.id, {
        reference_wall: refWall,
        known_length_meters: Number(knownLength),
        apply_detected_objects: applyObjects,
        check_wall_actual_meters: checkActualWidth
          ? Number(checkActualWidth)
          : null,
      });
      setCalResult(res);
      if (res.room?.point_cloud_path) {
        const pc = await api.getPointCloud(project.id, job.id);
        onPointCloudLoaded(pc);
      }
      onCalibrated(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setCalibrating(false);
    }
  }

  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div
        style={{
          padding: 10,
          borderRadius: 8,
          background: "rgba(20, 184, 166, 0.08)",
          border: "1px solid rgba(20, 184, 166, 0.28)",
          fontSize: 12,
          color: "#cbd5e1",
          lineHeight: 1.45,
        }}
      >
        <strong>Prototype Scanning Pipeline:</strong> Upload overlapping kitchen
        photos or a short walkthrough video. OpenCV extracts sharp keyframes,
        estimates room structure, generates a 3D point cloud, and calibrates
        real-world dimensions against your measured wall.
      </div>

      <form onSubmit={handleUpload} style={{ display: "grid", gap: 8 }}>
        <label className="label">Upload Photos or Video</label>
        <input
          className="input"
          type="file"
          multiple
          accept="image/*,video/*"
          onChange={(e) => setFiles(Array.from(e.target.files || []))}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={uploading || files.length === 0}
        >
          {uploading ? (
            <>
              <Loader2 size={14} /> Uploading...
            </>
          ) : (
            <>
              <Upload size={14} /> Run Scan Reconstruction ({files.length} file
              {files.length === 1 ? "" : "s"})
            </>
          )}
        </button>
      </form>

      {error && (
        <div
          style={{
            padding: 9,
            borderRadius: 8,
            background: "var(--danger-soft)",
            color: "#fecaca",
            fontSize: 12,
          }}
        >
          {error}
        </div>
      )}

      {job && (
        <div className="card" style={{ padding: 12, display: "grid", gap: 10 }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <span style={{ fontSize: 13, fontWeight: 600 }}>
              <Camera size={13} style={{ marginRight: 5 }} />
              Scan Job #{job.id}
            </span>
            <span className="badge badge-teal">{job.status}</span>
          </div>

          <div
            style={{
              height: 6,
              borderRadius: 999,
              background: "#0c131c",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${job.progress_pct}%`,
                height: "100%",
                background: "var(--teal)",
                transition: "width 0.3s ease",
              }}
            />
          </div>
          <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
            {job.status_message} ({job.frames_kept}/{job.frames_extracted} sharp
            frames kept)
          </div>

          {job.preview_frames_json?.length > 0 && (
            <div>
              <div className="label">Extracted Keyframes</div>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(3, 1fr)",
                  gap: 6,
                }}
              >
                {job.preview_frames_json.slice(0, 6).map((f) => (
                  <div
                    key={f.filename}
                    style={{
                      borderRadius: 6,
                      overflow: "hidden",
                      border: "1px solid var(--border)",
                      background: "#0b1118",
                    }}
                  >
                    <img
                      src={`${f.url}?token=${encodeURIComponent(token || "")}`}
                      alt={f.filename}
                      style={{ width: "100%", height: 48, objectFit: "cover" }}
                    />
                    <div
                      style={{
                        fontSize: 10,
                        padding: "2px 4px",
                        color: "var(--text-muted)",
                      }}
                    >
                      Sharp: {f.sharpness_score}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {(job.status === "awaiting_calibration" || job.status === "completed") && (
            <form
              onSubmit={handleCalibrate}
              style={{
                display: "grid",
                gap: 8,
                paddingTop: 10,
                borderTop: "1px solid var(--border)",
              }}
            >
              <div style={{ fontSize: 12, fontWeight: 700, color: "#5eead4" }}>
                <Ruler size={13} style={{ marginRight: 5 }} />
                Module 9: Scale Calibration
              </div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Uncalibrated estimate: {job.estimated_length}m ×{" "}
                {job.estimated_width}m × {job.estimated_height}m
              </div>

              <div className="grid-2">
                <div>
                  <label className="label">Reference Wall</label>
                  <select
                    className="select"
                    value={refWall}
                    onChange={(e) => setRefWall(e.target.value)}
                  >
                    <option value="north">North (Length)</option>
                    <option value="south">South (Length)</option>
                    <option value="east">East (Width)</option>
                    <option value="west">West (Width)</option>
                  </select>
                </div>
                <div>
                  <label className="label">Measured Length (m)</label>
                  <input
                    className="input"
                    type="number"
                    step="0.01"
                    min="1.5"
                    max="18"
                    value={knownLength}
                    onChange={(e) => setKnownLength(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div>
                <label className="label">
                  Optional Accuracy Check: Other Wall Actual (m)
                </label>
                <input
                  className="input"
                  type="number"
                  step="0.01"
                  placeholder="e.g., 3.50 to measure Error %"
                  value={checkActualWidth}
                  onChange={(e) => setCheckActualWidth(e.target.value)}
                />
              </div>

              <label
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: 12,
                  color: "var(--text-muted)",
                  cursor: "pointer",
                }}
              >
                <input
                  type="checkbox"
                  checked={applyObjects}
                  onChange={(e) => setApplyObjects(e.target.checked)}
                />
                Import detected kitchen objects ({job.detected_objects_json?.length || 0})
              </label>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={calibrating}
              >
                <Sparkles size={14} />
                {calibrating ? "Calibrating..." : "Calibrate & Build Editable 3D Room"}
              </button>
            </form>
          )}

          {calResult && (
            <div
              style={{
                padding: 10,
                borderRadius: 8,
                background: "var(--ok-soft)",
                border: "1px solid rgba(34,197,94,0.35)",
                fontSize: 12,
                color: "#bbf7d0",
              }}
            >
              <CheckCircle2 size={13} style={{ marginRight: 5 }} />
              Calibrated ({calResult.scale_factor}x): {calResult.calibrated_length}m ×{" "}
              {calResult.calibrated_width}m.
              {calResult.validation_error_pct !== null && (
                <div>
                  Independent wall Error (%):{" "}
                  <strong>{calResult.validation_error_pct}%</strong>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
