import { useState } from "react";
import { Box, CheckCircle2, Lock, Sparkles, UserPlus } from "lucide-react";
import { api, setStoredToken } from "../api";

export default function AuthView({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data =
        mode === "login"
          ? await api.login(email, password)
          : await api.register(name, email, password);
      setStoredToken(data.access_token);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function quickLogin(demoEmail, demoPass) {
    setError("");
    setLoading(true);
    try {
      const data = await api.login(demoEmail, demoPass);
      setStoredToken(data.access_token);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 24,
        background:
          "radial-gradient(circle at 20% 20%, rgba(20,184,166,0.16), transparent 45%), radial-gradient(circle at 80% 80%, rgba(15,76,92,0.22), transparent 45%), var(--bg)",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 920,
          display: "grid",
          gridTemplateColumns: "1.1fr 1fr",
          gap: 24,
          alignItems: "stretch",
        }}
      >
        <div
          className="card"
          style={{
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            background:
              "linear-gradient(160deg, rgba(15, 76, 92, 0.35), rgba(17, 25, 35, 0.96))",
          }}
        >
          <div>
            <div className="brand" style={{ fontSize: 22, marginBottom: 12 }}>
              <div className="brand-mark">
                <Box size={18} />
              </div>
              <span>RoomSense</span>
            </div>
            <p style={{ color: "#cbd5e1", fontSize: 15, lineHeight: 1.6 }}>
              AI-Powered 3D Room Reconstruction and Interior Design Platform for
              kitchens and rectangular spaces.
            </p>
            <div style={{ display: "grid", gap: 10, marginTop: 20 }}>
              {[
                "Manual 3D room creation with doors, windows & kitchen catalogue",
                "Real-time collision, door/window obstruction & walkway checks",
                "Simulated Annealing AI layout optimizer with score explanations",
                "Photo/video room scanning prototype with scale calibration",
              ].map((feat) => (
                <div
                  key={feat}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: 8,
                    fontSize: 13,
                    color: "#cbd5e1",
                  }}
                >
                  <CheckCircle2
                    size={16}
                    style={{ color: "#2dd4bf", flexShrink: 0, marginTop: 2 }}
                  />
                  <span>{feat}</span>
                </div>
              ))}
            </div>
          </div>

          <div
            style={{
              marginTop: 24,
              padding: 12,
              borderRadius: 10,
              background: "rgba(11, 17, 24, 0.65)",
              border: "1px solid var(--border)",
              fontSize: 12,
              color: "var(--text-muted)",
            }}
          >
            Note: Scanning & reconstruction are a calibrated prototype for
            rectangular rooms; measurements from media require known wall-length
            calibration.
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", gap: 8, marginBottom: 18 }}>
            <button
              type="button"
              className={`btn ${mode === "login" ? "btn-primary" : ""}`}
              style={{ flex: 1 }}
              onClick={() => {
                setMode("login");
                setError("");
              }}
            >
              <Lock size={14} /> Sign In
            </button>
            <button
              type="button"
              className={`btn ${mode === "register" ? "btn-primary" : ""}`}
              style={{ flex: 1 }}
              onClick={() => {
                setMode("register");
                setError("");
              }}
            >
              <UserPlus size={14} /> Register
            </button>
          </div>

          <form onSubmit={handleSubmit} style={{ display: "grid", gap: 12 }}>
            {mode === "register" && (
              <div>
                <label className="label">Full Name</label>
                <input
                  className="input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Akshay Kumar"
                  required
                />
              </div>
            )}
            <div>
              <label className="label">Email</label>
              <input
                className="input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="homeowner@roomsense.dev"
                required
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 6 characters"
                required
              />
            </div>

            {error && (
              <div
                style={{
                  padding: 10,
                  borderRadius: 8,
                  background: "var(--danger-soft)",
                  border: "1px solid rgba(239,68,68,0.4)",
                  color: "#fecaca",
                  fontSize: 12,
                }}
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading}
              style={{ marginTop: 4, padding: "10px 14px" }}
            >
              {loading
                ? "Please wait..."
                : mode === "login"
                ? "Sign In to RoomSense"
                : "Create Homeowner Account"}
            </button>
          </form>

          <div
            style={{
              marginTop: 20,
              paddingTop: 16,
              borderTop: "1px solid var(--border)",
            }}
          >
            <div className="label" style={{ marginBottom: 8 }}>
              Quick Demo Access
            </div>
            <div className="grid-2">
              <button
                type="button"
                className="btn btn-sm"
                disabled={loading}
                onClick={() =>
                  quickLogin("homeowner@roomsense.dev", "roomsense123")
                }
              >
                <Sparkles size={13} /> Demo Homeowner
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={loading}
                onClick={() => quickLogin("admin@roomsense.dev", "admin1234")}
              >
                <Lock size={13} /> Demo Admin
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
