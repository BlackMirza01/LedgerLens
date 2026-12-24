import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setReady(true);
      return;
    }
    api("/api/auth/me")
      .then(setUser)
      .catch(() => localStorage.removeItem("ll_token"))
      .finally(() => setReady(true));
  }, []);

  async function login(email, password) {
    const { access_token } = await api("/api/auth/login", {
      method: "POST",
      json: { email, password },
    });
    localStorage.setItem("ll_token", access_token);
    const me = await api("/api/auth/me");
    setUser(me);
    return me;
  }

  function logout() {
    localStorage.removeItem("ll_token");
    setUser(null);
  }

  return (
    <AuthCtx.Provider value={{ user, ready, login, logout }}>
      {children}
    </AuthCtx.Provider>
  );
}

export function useAuth() {
  return useContext(AuthCtx);
}
