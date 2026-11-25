"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  beginLogin,
  beginLogout,
  getUserName,
  initializeKeycloak,
} from "@/lib/keycloak";

type AuthState = "loading" | "authenticated" | "anonymous" | "error";
type AuthContextValue = {
  state: AuthState;
  userName: string;
  error: string;
  login: () => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>("loading");
  const [userName, setUserName] = useState("Signed in");
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    void initializeKeycloak().then(
      (authenticated) => {
        if (!mounted) return;
        setUserName(authenticated ? getUserName() : "Signed in");
        setState(authenticated ? "authenticated" : "anonymous");
      },
      () => {
        if (!mounted) return;
        setError("Could not connect to the sign-in service. Please try again.");
        setState("error");
      },
    );
    return () => {
      mounted = false;
    };
  }, []);

  const login = useCallback(() => beginLogin(), []);
  const logout = useCallback(() => beginLogout(), []);
  const value = useMemo(
    () => ({ state, userName, error, login, logout }),
    [state, userName, error, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}
