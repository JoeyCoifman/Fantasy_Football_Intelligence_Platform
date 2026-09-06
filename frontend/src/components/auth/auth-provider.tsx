"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  clearStoredSession,
  fetchCurrentUser,
  persistSession,
  readStoredSession,
  refreshSession,
  signInWithPassword,
  signUpWithPassword,
  syncProfile,
  updateProfile as updateProfileRequest,
} from "@/lib/auth-api";
import type {
  FantasyIqUser,
  SupabaseAuthSession,
} from "@/types/auth";

type AuthContextValue = {
  session: SupabaseAuthSession | null;
  user: FantasyIqUser | null;
  isLoading: boolean;
  error: string;
  signIn: (
    email: string,
    password: string,
  ) => Promise<void>;
  register: (
    displayName: string,
    email: string,
    password: string,
  ) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  updateProfile: (values: {
    displayName: string;
    avatarUrl: string | null;
    favoriteNflTeam: string | null;
  }) => Promise<void>;
};

const AuthContext =
  createContext<AuthContextValue | null>(null);

export function AuthProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [session, setSession] =
    useState<SupabaseAuthSession | null>(null);
  const [user, setUser] =
    useState<FantasyIqUser | null>(null);
  const [isLoading, setIsLoading] =
    useState(true);
  const [error, setError] = useState("");

  const loadSession = useCallback(async () => {
    const storedSession = readStoredSession();

    if (!storedSession) {
      setSession(null);
      setUser(null);
      setIsLoading(false);
      return;
    }

    try {
      const activeSession =
        await ensureFreshSession(storedSession);
      persistSession(activeSession);
      setSession(activeSession);

      const profile = await syncProfile({
        accessToken: activeSession.access_token,
      });
      setUser(profile);
      setError("");
    } catch (requestError) {
      console.error(requestError);
      clearStoredSession();
      setSession(null);
      setUser(null);
      setError(getReadableAuthError(requestError));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadSession();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadSession]);

  useEffect(() => {
    if (!session?.refresh_token) {
      return;
    }

    const expiresAtMs =
      (session.expires_at ?? 0) * 1000;
    const refreshDelayMs = Math.max(
      expiresAtMs - Date.now() - 60_000,
      30_000,
    );

    const timer = window.setTimeout(() => {
      void refreshSession(session.refresh_token)
        .then((nextSession) => {
          persistSession(nextSession);
          setSession(nextSession);
        })
        .catch((requestError: unknown) => {
          console.error(requestError);
          clearStoredSession();
          setSession(null);
          setUser(null);
          setError(
            "Your session expired. Please sign in again.",
          );
        });
    }, refreshDelayMs);

    return () => window.clearTimeout(timer);
  }, [session]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      setIsLoading(true);
      setError("");

      try {
        const nextSession =
          await signInWithPassword(email, password);
        persistSession(nextSession);
        setSession(nextSession);
        const profile = await syncProfile({
          accessToken: nextSession.access_token,
        });
        setUser(profile);
      } catch (requestError) {
        setError(getReadableAuthError(requestError));
        throw requestError;
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  const register = useCallback(
    async (
      displayName: string,
      email: string,
      password: string,
    ) => {
      setIsLoading(true);
      setError("");

      try {
        const nextSession =
          await signUpWithPassword({
            displayName,
            email,
            password,
          });
        persistSession(nextSession);
        setSession(nextSession);
        const profile = await syncProfile({
          accessToken: nextSession.access_token,
          displayName,
        });
        setUser(profile);
      } catch (requestError) {
        setError(getReadableAuthError(requestError));
        throw requestError;
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  const logout = useCallback(() => {
    clearStoredSession();
    setSession(null);
    setUser(null);
    setError("");
  }, []);

  const refreshUser = useCallback(async () => {
    if (!session) {
      return;
    }

    const profile = await fetchCurrentUser(
      session.access_token,
    );
    setUser(profile);
  }, [session]);

  const updateProfile = useCallback(
    async (values: {
      displayName: string;
      avatarUrl: string | null;
      favoriteNflTeam: string | null;
    }) => {
      if (!session) {
        throw new Error("Sign in before updating your profile.");
      }

      const profile = await updateProfileRequest({
        accessToken: session.access_token,
        displayName: values.displayName,
        avatarUrl: values.avatarUrl,
        favoriteNflTeam: values.favoriteNflTeam,
      });
      setUser(profile);
    },
    [session],
  );

  const value = useMemo(
    () => ({
      session,
      user,
      isLoading,
      error,
      signIn,
      register,
      logout,
      refreshUser,
      updateProfile,
    }),
    [
      error,
      isLoading,
      logout,
      refreshUser,
      register,
      session,
      signIn,
      updateProfile,
      user,
    ],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used within AuthProvider.",
    );
  }

  return context;
}

async function ensureFreshSession(
  session: SupabaseAuthSession,
) {
  const expiresAt = session.expires_at ?? 0;
  const refreshAt = Math.floor(Date.now() / 1000) + 60;

  if (expiresAt > refreshAt) {
    return session;
  }

  return refreshSession(session.refresh_token);
}

function getReadableAuthError(error: unknown) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return "Authentication request failed.";
}
