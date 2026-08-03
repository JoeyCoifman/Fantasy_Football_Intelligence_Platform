import type {
  FantasyLeagueCreate,
  FantasyLeagueResponse,
  FantasyLeagueUpdate,
  FantasyRosterPlayerCreate,
  FantasyRosterPlayerResponse,
  FantasyTeamCreate,
  FantasyTeamDetailResponse,
  FantasyTeamResponse,
  FantasyTeamUpdate,
} from "@/types/fantasy-team";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export class FantasyTeamApiError extends Error {
  status: number | null;

  constructor(
    message: string,
    status: number | null = null,
  ) {
    super(message);
    this.name = "FantasyTeamApiError";
    this.status = status;
  }
}

export function isFantasyApiNotFoundError(
  error: unknown,
) {
  return (
    error instanceof FantasyTeamApiError &&
    error.status === 404
  );
}

export async function createFantasyLeague(
  payload: FantasyLeagueCreate,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyLeagueResponse>(
    "/fantasy/leagues",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function updateFantasyLeague(
  leagueId: number,
  payload: FantasyLeagueUpdate,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyLeagueResponse>(
    `/fantasy/leagues/${leagueId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function createFantasyTeam(
  payload: FantasyTeamCreate,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyTeamResponse>(
    "/fantasy/teams",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function fetchFantasyTeam(
  teamId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyTeamDetailResponse>(
    `/fantasy/teams/${teamId}`,
    {
      signal,
    },
  );
}

export async function updateFantasyTeam(
  teamId: number,
  payload: FantasyTeamUpdate,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyTeamResponse>(
    `/fantasy/teams/${teamId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function replaceFantasyRoster(
  teamId: number,
  payload: FantasyRosterPlayerCreate[],
  signal?: AbortSignal,
) {
  return requestFantasy<
    FantasyRosterPlayerResponse[]
  >(`/fantasy/teams/${teamId}/roster`, {
    method: "PUT",
    body: JSON.stringify(payload),
    signal,
  });
}

async function requestFantasy<T>(
  path: string,
  init: RequestInit = {},
) {
  if (!API_BASE_URL) {
    throw new FantasyTeamApiError(
      "The API address is not configured.",
      null,
    );
  }

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...init.headers,
      },
    },
  );

  if (!response.ok) {
    throw new FantasyTeamApiError(
      await readErrorMessage(response),
      response.status,
    );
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
    // Fall back to the HTTP status text below.
  }

  return (
    response.statusText ||
    `Fantasy team request failed with status ${response.status}.`
  );
}
