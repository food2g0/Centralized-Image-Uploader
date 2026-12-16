import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { login as apiLogin, logout as apiLogout, getCurrentUser, setCsrfToken, type User } from "./api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  signIn: (username: string, password: string, remember?: boolean) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

// Cached ONLY for instant, optimistic UI on load (e.g. show "Welcome, X"
// before the network round-trip finishes) - not the source of truth for
// whether the user is actually logged in. The real session lives in an
// httpOnly cookie the browser manages (JS can't read it, which is the
// point - an XSS payload can't steal it the way a localStorage token
// could). Every request still needs that cookie to succeed server-side
// regardless of what's cached here, and /auth/me verifies it on load.
function loadCachedUser(): User | null {
  const raw = localStorage.getItem("rms_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(loadCachedUser);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getCurrentUser()
      .then((result) => {
        setUser(result.user);
        setCsrfToken(result.csrf_token);
        localStorage.setItem("rms_user", JSON.stringify(result.user));
      })
      .catch(() => {
        setUser(null);
        setCsrfToken(null);
        localStorage.removeItem("rms_user");
      })
      .finally(() => setLoading(false));
  }, []);

  async function signIn(username: string, password: string, remember = true) {
    const result = await apiLogin(username, password, remember);
    setCsrfToken(result.csrf_token);
    localStorage.setItem("rms_user", JSON.stringify(result.user));
    setUser(result.user);
  }

  async function signOut() {
    try {
      await apiLogout();
    } finally {
      setCsrfToken(null);
      localStorage.removeItem("rms_user");
      setUser(null);
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
