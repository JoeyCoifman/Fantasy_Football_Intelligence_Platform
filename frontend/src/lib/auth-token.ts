export async function getAccessToken() {
  if (typeof window === "undefined") {
    return null;
  }

  const directToken =
    readAccessToken(
      window.localStorage.getItem(
        "fantasy-iq-auth-session",
      ),
    ) ??
    window.localStorage.getItem("fantasy-iq-access-token") ??
    window.sessionStorage.getItem("fantasy-iq-access-token");

  if (directToken) {
    return directToken;
  }

  for (const storage of [
    window.localStorage,
    window.sessionStorage,
  ]) {
    for (let index = 0; index < storage.length; index += 1) {
      const key = storage.key(index);

      if (
        !key ||
        !key.startsWith("sb-") ||
        !key.endsWith("-auth-token")
      ) {
        continue;
      }

      const token = readAccessToken(
        storage.getItem(key),
      );

      if (token) {
        return token;
      }
    }
  }

  return null;
}

function readAccessToken(
  serializedSession: string | null,
) {
  if (!serializedSession) {
    return null;
  }

  try {
    const parsedSession = JSON.parse(
      serializedSession,
    ) as {
      access_token?: unknown;
      currentSession?: {
        access_token?: unknown;
      };
      session?: {
        access_token?: unknown;
      };
    };

    if (
      typeof parsedSession.access_token === "string"
    ) {
      return parsedSession.access_token;
    }

    if (
      typeof parsedSession.currentSession
        ?.access_token === "string"
    ) {
      return parsedSession.currentSession.access_token;
    }

    if (
      typeof parsedSession.session?.access_token ===
      "string"
    ) {
      return parsedSession.session.access_token;
    }
  } catch {
    return null;
  }

  return null;
}
