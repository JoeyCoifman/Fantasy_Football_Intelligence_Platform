import type {
  DraftBoardPlayer,
  DraftSessionCreate,
  DraftSessionDetailResponse,
  DraftSessionListResponse,
} from "@/types/draft-assistant";
import { getAccessToken } from "@/lib/auth-token";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export async function listDraftSessions(
  signal?: AbortSignal,
) {
  return requestDraft<DraftSessionListResponse>(
    "/draft/sessions",
    {
      signal,
    },
  );
}

export async function createDraftSession(
  payload: DraftSessionCreate,
  signal?: AbortSignal,
) {
  return requestDraft<DraftSessionDetailResponse>(
    "/draft/sessions",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function getDraftSession(
  sessionId: number,
  signal?: AbortSignal,
) {
  return requestDraft<DraftSessionDetailResponse>(
    `/draft/sessions/${sessionId}`,
    {
      signal,
    },
  );
}

export async function recordDraftPick(
  sessionId: number,
  player: Pick<DraftBoardPlayer, "player_id">,
  isUserPick: boolean,
  includeAnalysis = true,
) {
  return requestDraft<DraftSessionDetailResponse>(
    `/draft/sessions/${sessionId}/picks?include_analysis=${includeAnalysis}`,
    {
      method: "POST",
      body: JSON.stringify({
        player_id: player.player_id,
        is_user_pick: isUserPick,
      }),
    },
  );
}

export async function undoLatestDraftPick(
  sessionId: number,
) {
  return requestDraft<DraftSessionDetailResponse>(
    `/draft/sessions/${sessionId}/picks/latest`,
    {
      method: "DELETE",
    },
  );
}

export async function resetDraftSession(
  sessionId: number,
) {
  return requestDraft<DraftSessionDetailResponse>(
    `/draft/sessions/${sessionId}/reset`,
    {
      method: "POST",
    },
  );
}

export async function deleteDraftSession(
  sessionId: number,
) {
  return requestDraft<null>(
    `/draft/sessions/${sessionId}`,
    {
      method: "DELETE",
    },
  );
}

async function requestDraft<T = unknown>(
  path: string,
  init: RequestInit = {},
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  const accessToken = await getAccessToken();

  const request = {
    ...init,
    cache: "no-store" as const,
    headers: {
      "Content-Type": "application/json",
      ...(accessToken
        ? {
            Authorization: `Bearer ${accessToken}`,
          }
        : {}),
      ...init.headers,
    },
  };
  const requestUrl = `${API_BASE_URL}${path}`;
  const isRead = !init.method || init.method === "GET";
  let response: Response;
  try {
    response = await fetch(requestUrl, request);
  } catch (error) {
    if (!isRead || init.signal?.aborted) {
      throw error;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
    response = await fetch(requestUrl, request);
  }

  if (!response.ok) {
    throw new Error(
      await readErrorMessage(response),
    );
  }

  if (response.status === 204) {
    return null as T;
  }

  return (await response.json()) as T;
}

async function readErrorMessage(
  response: Response,
) {
  try {
    const data = (await response.json()) as {
      detail?: unknown;
    };

    if (typeof data.detail === "string") {
      return data.detail;
    }

    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) =>
          typeof item === "object" &&
          item !== null &&
          "msg" in item
            ? String(item.msg)
            : "Request validation failed.",
        )
        .join(" ");
    }
  } catch {
    // Fall back to status text below.
  }

  return (
    response.statusText ||
    `Draft request failed with status ${response.status}.`
  );
}
