import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchHealth } from '../api/client';
import type { HealthInfo } from '../types/recipe';

interface AppContextValue {
  health: HealthInfo | null;
  loadingHealth: boolean;
  workspaceUser: { name: string; label: string };
  signInModalOpen: boolean;
  setSignInModalOpen: (open: boolean) => void;
  refreshHealth: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [loadingHealth, setLoadingHealth] = useState(true);
  const [signInModalOpen, setSignInModalOpen] = useState(false);

  const refreshHealth = useCallback(async () => {
    try {
      const info = await fetchHealth();
      setHealth(info);
    } catch {
      setHealth(null);
    } finally {
      setLoadingHealth(false);
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  return (
    <AppContext.Provider
      value={{
        health,
        loadingHealth,
        workspaceUser: {
          name: 'Family Kitchen Workspace',
          label: 'Single-User Demo Profile',
        },
        signInModalOpen,
        setSignInModalOpen,
        refreshHealth,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext() {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error('useAppContext must be used within AppProvider');
  }
  return ctx;
}
