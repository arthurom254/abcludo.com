import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";

const AuthContext = createContext(null);

/** Signed-in user from the session cookie. `user` is undefined while loading, null when signed out. */
export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined);
  const refresh = useCallback(() => api("me").then((d) => setUser(d.user)).catch(() => setUser(null)), []);
  useEffect(() => void refresh(), [refresh]);
  const enter = (path) => (body) => api(path, body).then((d) => setUser(d.user));
  const value = { user, refresh, login: enter("login"), register: enter("register"), logout: () => api("logout", {}).then(() => setUser(null)) };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
