import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import type { User, UserSettings } from '../types';

interface AuthContextValue {
  user: User | null;
  settings: UserSettings | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => void;
  refreshSettings: () => Promise<void>;
  setSettings: React.Dispatch<React.SetStateAction<UserSettings | null>>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshSettings = useCallback(async () => {
    try {
      const res = await api.get<UserSettings>('/settings');
      setSettings(res.data);
    } catch {
      // Settings remain null until authenticated
    }
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('apms_token');
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get<User>('/auth/me')
      .then(async (res) => {
        setUser(res.data);
        await refreshSettings();
      })
      .catch(() => {
        localStorage.removeItem('apms_token');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, [refreshSettings]);

  const login = async (email: string, password: string) => {
    const res = await api.post('/auth/login', { email, password });
    localStorage.setItem('apms_token', res.data.access_token);
    setUser(res.data.user);
    await refreshSettings();
  };

  const register = async (email: string, fullName: string, password: string) => {
    const res = await api.post('/auth/register', { email, full_name: fullName, password });
    localStorage.setItem('apms_token', res.data.access_token);
    setUser(res.data.user);
    await refreshSettings();
  };

  const logout = () => {
    localStorage.removeItem('apms_token');
    setUser(null);
    setSettings(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, settings, loading, login, register, logout, refreshSettings, setSettings }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
