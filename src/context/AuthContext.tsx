import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { setAuthLostHandler } from '../api/http';
import { authService, type LoginInput, type RegisterInput } from '../api/services';
import type { User } from '../types';

interface AuthValue {
  user: User | null;
  login: (i: LoginInput) => Promise<void>;
  register: (i: RegisterInput) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => authService.current());
  const login = useCallback(async (i: LoginInput) => setUser(await authService.login(i)), []);
  const register = useCallback(async (i: RegisterInput) => setUser(await authService.register(i)), []);
  const logout = useCallback(() => { authService.logout(); setUser(null); }, []);
  // The server session expired and could not be renewed: return to the sign-in screen.
  useEffect(() => {
    setAuthLostHandler(() => { authService.logout(); setUser(null); });
    return () => setAuthLostHandler(null);
  }, []);
  const value = useMemo(() => ({ user, login, register, logout }), [user, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
