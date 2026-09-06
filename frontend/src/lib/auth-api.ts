import type {
  AuthConfig,
  FantasyIqUser,
  SupabaseAuthSession,
} from "@/types/auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

const AUTH_SESSION_STORAGE_KEY =
  "fantasy-iq-auth-session";
const ACCESS_TOKEN_STORAGE_KEY =
  "fantasy-iq-access-token";

let authConfigPromise: Promise<AuthConfig> | null = null;

export async function getAuthConfig() {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  if (!authConfigPromise) {
    authConfigPromise = fetch(
      `${API_BASE_URL}/auth/config`,
      {
        cache: "no-store",
      },
    ).then(async (response) => {
      if (!response.ok) {
        throw new Error(
          `Auth config request failed with status ${response.status}.`,
        );
      }

      return (await response.json()) as AuthConfig;
    });
  }

  return authConfigPromise;
}

export async function signInWithPassword(
  email: string,
  password: string,
) {
  const config = await getAuthConfig();
  const response = await fetch(
    `${config.supabase_url}/auth/v1/token?grant_type=password`,
    {
      method: "POST",
      headers: buildSupabaseHeaders(config),
      body: JSON.stringify({
        email,
        password,
      }),
    },
  );

  if (!response.ok) {
    throw new Error(await readAuthError(response));
  }

  return normalizeSession(
    (await response.json()) as SupabaseAuthSession,
  );
}

export async function signUpWithPassword({
  displayName,
  email,
  password,
}: {
  displayName: string;
  email: string;
  password: string;
}) {
  await requestPublicBackend<FantasyIqUser>(
    "/auth/register",
    {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        display_name: displayName,
      }),
    },
  );

  return signInWithPassword(email, password);
}

export async function refreshSession(
  refreshToken: string,
) {
  const config = await getAuthConfig();
  const response = await fetch(
    `${config.supabase_url}/auth/v1/token?grant_type=refresh_token`,
    {
      method: "POST",
      headers: buildSupabaseHeaders(config),
      body: JSON.stringify({
        refresh_token: refreshToken,
      }),
    },
  );

  if (!response.ok) {
    throw new Error(await readAuthError(response));
  }

  return normalizeSession(
    (await response.json()) as SupabaseAuthSession,
  );
}

export async function fetchCurrentUser(
  accessToken: string,
) {
  return requestAuthBackend<FantasyIqUser>(
    "/auth/me",
    accessToken,
  );
}

export async function syncProfile({
  accessToken,
  displayName,
}: {
  accessToken: string;
  displayName?: string | null;
}) {
  return requestAuthBackend<FantasyIqUser>(
    "/auth/sync-profile",
    accessToken,
    {
      method: "POST",
      body: JSON.stringify({
        display_name: displayName || null,
      }),
    },
  );
}

export async function updateProfile({
  accessToken,
  displayName,
  avatarUrl,
  favoriteNflTeam,
}: {
  accessToken: string;
  displayName: string;
  avatarUrl: string | null;
  favoriteNflTeam: string | null;
}) {
  return requestAuthBackend<FantasyIqUser>(
    "/auth/profile",
    accessToken,
    {
      method: "PATCH",
      body: JSON.stringify({
        display_name: displayName,
        avatar_url: avatarUrl,
        favorite_nfl_team: favoriteNflTeam,
      }),
    },
  );
}

export function readStoredSession() {
  if (typeof window === "undefined") {
    return null;
  }

  const serializedSession =
    window.localStorage.getItem(
      AUTH_SESSION_STORAGE_KEY,
    );

  if (!serializedSession) {
    return null;
  }

  try {
    return JSON.parse(
      serializedSession,
    ) as SupabaseAuthSession;
  } catch {
    clearStoredSession();
    return null;
  }
}

export function persistSession(
  session: SupabaseAuthSession,
) {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.setItem(
    AUTH_SESSION_STORAGE_KEY,
    JSON.stringify(session),
  );
  window.localStorage.setItem(
    ACCESS_TOKEN_STORAGE_KEY,
    session.access_token,
  );
}

export function clearStoredSession() {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.removeItem(
    AUTH_SESSION_STORAGE_KEY,
  );
  window.localStorage.removeItem(
    ACCESS_TOKEN_STORAGE_KEY,
  );
}

function normalizeSession(
  session: SupabaseAuthSession,
) {
  const expiresAt =
    session.expires_at ??
    Math.floor(Date.now() / 1000) +
      Number(session.expires_in ?? 3600);

  return {
    ...session,
    expires_at: expiresAt,
  };
}

function buildSupabaseHeaders(config: AuthConfig) {
  return {
    apikey: config.supabase_anon_key,
    Authorization: `Bearer ${config.supabase_anon_key}`,
    "Content-Type": "application/json",
  };
}

async function requestAuthBackend<T>(
  path: string,
  accessToken: string,
  init: RequestInit = {},
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
      ...init.headers,
    },
  });

  if (!response.ok) {
    throw new Error(await readAuthError(response));
  }

  return (await response.json()) as T;
}

async function requestPublicBackend<T>(
  path: string,
  init: RequestInit = {},
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...init.headers,
    },
  });

  if (!response.ok) {
    throw new Error(await readAuthError(response));
  }

  return (await response.json()) as T;
}

async function readAuthError(response: Response) {
  try {
    const data = (await response.json()) as {
      error_description?: string;
      msg?: string;
      message?: string;
      detail?: unknown;
    };

    if (typeof data.detail === "string") {
      return data.detail;
    }

    if (Array.isArray(data.detail)) {
      const fieldLabels: Record<string, string> = {
        email: "Email",
        password: "Password",
        display_name: "Display name",
      };
      const messages = data.detail.flatMap((issue: unknown) => {
        if (!issue || typeof issue !== "object" || !("msg" in issue) || typeof issue.msg !== "string") {
          return [];
        }
        const location = "loc" in issue && Array.isArray(issue.loc) ? issue.loc : [];
        const field = location.at(-1);
        const label = typeof field === "string" ? fieldLabels[field] : undefined;
        return [label ? `${label}: ${issue.msg}` : issue.msg];
      });
      if (messages.length) {
        return messages.join(" ");
      }
    }

    return (
      data.error_description ??
      data.message ??
      data.msg ??
      response.statusText
    );
  } catch {
    return response.statusText || "Authentication request failed.";
  }
}
