import { useEffect, useState } from "react";
import { GitCompare, X } from "lucide-react";
import { api } from "../api";

export default function VersionCompareModal({ projectId, versions, onClose }) {
  const [verA, setVerA] = useState(versions[1]?.id || versions[0]?.id || "");
  const [verB, setVerB] = useState(versions[0]?.id || "");
  const [comparison, setComparison] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!verA || !verB) return;
    let active = true;
    setLoading(true);
    api
      .compareVersions(projectId, verA, verB)
      .then((res) => {
        if (active) setComparison(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId, verA, verB]);

  return (
    <div className="modal-backdrop">
      <div className="modal-card" style={{ maxWidth: 780 }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 14,
          }}
        >
          <h2 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
            <GitCompare size={18} /> Compare Design Versions
          </h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={14} /> Close
          </button>
        </div>

        <div className="grid-2" style={{ marginBottom: 16 }}>
          <div>
            <label className="label">Version A (Baseline)</label>
            <select
              className="select"
              value={verA}
              onChange={(e) => setVerA(Number(e.target.value))}
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  v{v.version_number} — {v.name} (Score {v.layout_score})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Version B (Candidate)</label>
            <select
              className="select"
              value={verB}
              onChange={(e) => setVerB(Number(e.target.value))}
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  v{v.version_number} — {v.name} (Score {v.layout_score})
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading && (
          <div style={{ color: "var(--text-muted)", fontSize: 13 }}>
            Computing comparison...
          </div>
        )}

        {comparison && !loading && (
          <div style={{ display: "grid", gap: 14 }}>
            <div
              className="card"
              style={{
                background: "rgba(20,184,166,0.08)",
                borderColor: "rgba(20,184,166,0.3)",
              }}
            >
              <div className="label" style={{ color: "#5eead4" }}>
                Delta Summary
              </div>
              <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: 13 }}>
                {comparison.summary.map((line, i) => (
                  <li key={i} style={{ marginBottom: 4 }}>
                    {line}
                  </li>
                ))}
              </ul>
            </div>

            <div className="grid-2">
              {[comparison.version_a, comparison.version_b].map((v, idx) => (
                <div key={v.id} className="card">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <strong>
                      {idx === 0 ? "A" : "B"}: v{v.version_number} {v.name}
                    </strong>
                    <span className="badge badge-teal">{v.layout_score}/100</span>
                  </div>
                  <div
                    style={{
                      fontSize: 12,
                      color: "var(--text-muted)",
                      marginTop: 6,
                    }}
                  >
                    Source: {v.source} · Items: {v.items.length} · Warnings:{" "}
                    {v.warnings_json.length}
                  </div>
                  {v.explanation && (
                    <p style={{ fontSize: 12, marginTop: 8, color: "#cbd5e1" }}>
                      {v.explanation}
                    </p>
                  )}
                  <div style={{ marginTop: 8, display: "grid", gap: 4 }}>
                    {Object.entries(v.score_breakdown_json || {}).map(
                      ([k, val]) =>
                        k !== "total_score" && (
                          <div
                            key={k}
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              fontSize: 12,
                            }}
                          >
                            <span style={{ color: "var(--text-muted)" }}>
                              {k.replace(/_/g, " ")}
                            </span>
                            <span>{val}</span>
                          </div>
                        )
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
