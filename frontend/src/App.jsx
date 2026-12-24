import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Login from "./pages/Login";
import Documents from "./pages/Documents";
import Review from "./pages/Review";
import Approvals from "./pages/Approvals";
import Reports from "./pages/Reports";

function Shell({ children }) {
  const { user, logout } = useAuth();
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          Ledger<span>Lens</span>
        </div>
        <nav className="nav">
          <NavLink to="/" end>
            Documents
          </NavLink>
          <NavLink to="/review">Review</NavLink>
          <NavLink to="/approvals">Approvals</NavLink>
          <NavLink to="/reports">Reports</NavLink>
        </nav>
        <div className="user-chip">
          <span>
            {user.full_name || user.email} · {user.role}
          </span>
          <button className="btn ghost" type="button" onClick={logout}>
            Log out
          </button>
        </div>
      </header>
      {children}
    </div>
  );
}

function Private({ children }) {
  const { user, ready } = useAuth();
  if (!ready) return <div className="login-wrap muted">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Shell>{children}</Shell>;
}

export default function App() {
  const { user, ready } = useAuth();
  if (!ready) return <div className="login-wrap muted">Loading…</div>;

  return (
    <Routes>
      <Route
        path="/login"
        element={user ? <Navigate to="/" replace /> : <Login />}
      />
      <Route
        path="/"
        element={
          <Private>
            <Documents />
          </Private>
        }
      />
      <Route
        path="/review"
        element={
          <Private>
            <Review />
          </Private>
        }
      />
      <Route
        path="/approvals"
        element={
          <Private>
            <Approvals />
          </Private>
        }
      />
      <Route
        path="/reports"
        element={
          <Private>
            <Reports />
          </Private>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
