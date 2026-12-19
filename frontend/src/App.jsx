import { useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "./api";
import AdminConsole from "./components/AdminConsole";
import AuthView from "./components/AuthView";
import EditorWorkspace from "./components/EditorWorkspace";
import ProjectsDashboard from "./components/ProjectsDashboard";

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activeProject, setActiveProject] = useState(null);
  const [showAdmin, setShowAdmin] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setStoredToken(null))
      .finally(() => setCheckingAuth(false));
  }, []);

  function handleLogout() {
    setStoredToken(null);
    setUser(null);
    setActiveProject(null);
    setShowAdmin(false);
  }

  if (checkingAuth) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          color: "var(--text-muted)",
        }}
      >
        Initializing RoomSense...
      </div>
    );
  }

  if (!user) {
    return <AuthView onAuthenticated={(u) => setUser(u)} />;
  }

  if (showAdmin && user.role === "admin") {
    return <AdminConsole user={user} onBack={() => setShowAdmin(false)} />;
  }

  if (activeProject) {
    return (
      <EditorWorkspace
        projectId={activeProject.id}
        initialLeftTab={activeProject.tab}
        onBack={() => setActiveProject(null)}
      />
    );
  }

  return (
    <ProjectsDashboard
      user={user}
      onOpenProject={(id, tab = "catalog") =>
        setActiveProject({ id, tab: tab === "editor" ? "catalog" : tab })
      }
      onOpenAdmin={() => setShowAdmin(true)}
      onLogout={handleLogout}
    />
  );
}
