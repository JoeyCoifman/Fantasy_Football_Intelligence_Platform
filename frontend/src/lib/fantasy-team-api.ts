import type {
  FantasyLeagueCreate,
  FantasyLeagueResponse,
  FantasyLeagueUpdate,
  LeagueInvitationAcceptResponse,
  LeagueInvitationAcceptPayload,
  LeagueInvitationCreate,
  MyLeagueInvitation,
  LeagueCommissionerRequest,
  LeagueCommissionerRequestCreate,
  LeagueCommissionerRequestUpdate,
  LeagueDraftDeleteResponse,
  LeagueDraftLaunchResponse,
  LeagueDraftRoomState,
  LeagueDraftState,
  LeagueInvitationPreview,
  LeagueInvitationResponse,
  LeagueMember,
  FantasyRosterPlayerCreate,
  FantasyRosterPlayerResponse,
  TeamAnalytics,
  FantasyTeamCreate,
  FantasyTeamDetailResponse,
  FantasyTeamResponse,
  FantasyTeamUpdate,
} from "@/types/fantasy-team";
import { getAccessToken } from "@/lib/auth-token";
import type {
  LeagueActivity,
  LeagueLineup,
  LeagueMatchup,
  LeagueOverview,
  LeaguePlayerAvailability,
  LeagueStanding,
  LeagueTrade,
  PlayoffState,
  WaiverClaim,
} from "@/types/league-season";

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
    "/leagues",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function listFantasyLeagues(
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyLeagueResponse[]>(
    "/leagues",
    {
      signal,
    },
  );
}

export async function getFantasyLeague(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyLeagueResponse>(
    `/leagues/${leagueId}`,
    {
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
    `/leagues/${leagueId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function deleteFantasyLeague(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<void>(`/leagues/${leagueId}`, {
    method: "DELETE",
    signal,
  });
}

export async function fetchMyLeagueTeam(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<FantasyTeamDetailResponse>(
    `/leagues/${leagueId}/my-team`,
    {
      signal,
    },
  );
}

export async function listLeagueMembers(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueMember[]>(
    `/leagues/${leagueId}/members`,
    {
      signal,
    },
  );
}

export async function removeLeagueMember(
  leagueId: number,
  memberUserId: string,
  signal?: AbortSignal,
) {
  return requestFantasy<void>(
    `/leagues/${leagueId}/members/${encodeURIComponent(memberUserId)}`,
    {
      method: "DELETE",
      signal,
    },
  );
}

export async function createLeagueInvitation(
  leagueId: number,
  payload: LeagueInvitationCreate,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueInvitationResponse>(
    `/leagues/${leagueId}/invitations`,
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function acceptLeagueInvitation(
  token: string,
  payload?: LeagueInvitationAcceptPayload,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueInvitationAcceptResponse>(
    `/league-invitations/${encodeURIComponent(token)}/accept`,
    {
      method: "POST",
      body: payload ? JSON.stringify(payload) : undefined,
      signal,
    },
  );
}

export async function previewLeagueInvitation(
  token: string,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueInvitationPreview>(
    `/league-invitations/${encodeURIComponent(token)}`,
    {
      signal,
    },
  );
}

export async function listMyLeagueInvitations(
  signal?: AbortSignal,
) {
  return requestFantasy<MyLeagueInvitation[]>(
    "/league-invitations",
    {
      signal,
    },
  );
}

export async function getLeagueDraftState(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftState>(
    `/leagues/${leagueId}/draft`,
    {
      signal,
    },
  );
}

export async function launchLeagueDraft(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftLaunchResponse>(
    `/leagues/${leagueId}/draft/launch`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function startLeagueDraftCountdown(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftLaunchResponse>(
    `/leagues/${leagueId}/draft/countdown`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function getLeagueOverview(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueOverview>(`/leagues/${leagueId}/overview`, { signal });
}

export async function getLeagueLineup(
  leagueId: number,
  week?: number,
  signal?: AbortSignal,
) {
  const query = week ? `?week=${week}` : "";
  return requestFantasy<LeagueLineup>(`/leagues/${leagueId}/lineup${query}`, { signal });
}

export async function saveLeagueLineup(
  leagueId: number,
  week: number,
  assignments: Array<{ player_id: string; slot: string }>,
) {
  return requestFantasy<LeagueLineup>(`/leagues/${leagueId}/lineup?week=${week}`, {
    method: "PUT",
    body: JSON.stringify({ assignments }),
  });
}

export async function getLeagueMatchup(
  leagueId: number,
  week?: number,
  signal?: AbortSignal,
) {
  const query = week ? `?week=${week}` : "";
  return requestFantasy<LeagueMatchup | null>(`/leagues/${leagueId}/matchup${query}`, { signal });
}

export async function generateLeagueSchedule(leagueId: number) {
  return requestFantasy<{ matchups_created: number; regular_season_weeks: number }>(
    `/leagues/${leagueId}/schedule`,
    { method: "POST" },
  );
}

export async function getLeagueWeekSchedule(
  leagueId: number,
  week: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueMatchup[]>(
    `/leagues/${leagueId}/schedule?week=${week}`,
    { signal },
  );
}

export async function finalizeLeagueWeek(leagueId: number, week: number) {
  return requestFantasy<{ finalized_matchups: number; already_finalized_matchups: number }>(
    `/leagues/${leagueId}/weeks/${week}/finalize`,
    { method: "POST" },
  );
}

export async function getLeagueStandings(leagueId: number, signal?: AbortSignal) {
  return requestFantasy<LeagueStanding[]>(`/leagues/${leagueId}/standings`, { signal });
}

export async function getLeaguePlayoffs(leagueId: number, signal?: AbortSignal) {
  return requestFantasy<PlayoffState>(`/leagues/${leagueId}/playoffs`, { signal });
}

export async function getLeagueActivity(leagueId: number, signal?: AbortSignal) {
  return requestFantasy<LeagueActivity[]>(`/leagues/${leagueId}/activity`, { signal });
}

export async function getLeaguePlayers(
  leagueId: number,
  filters: { search?: string; position?: string; limit?: number },
  signal?: AbortSignal,
) {
  const query = new URLSearchParams();
  if (filters.search) query.set("search", filters.search);
  if (filters.position) query.set("position", filters.position);
  query.set("limit", String(filters.limit ?? 50));
  return requestFantasy<LeaguePlayerAvailability[]>(
    `/leagues/${leagueId}/league-players?${query.toString()}`,
    { signal },
  );
}

export async function transactLeagueRoster(
  leagueId: number,
  payload: { add_player_id?: string | null; drop_player_id?: string | null },
) {
  return requestFantasy<{ message: string }>(`/leagues/${leagueId}/roster-transactions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listWaiverClaims(leagueId: number, signal?: AbortSignal) {
  return requestFantasy<WaiverClaim[]>(`/leagues/${leagueId}/waiver-claims`, { signal });
}

export async function createWaiverClaim(
  leagueId: number,
  payload: { player_id: string; drop_player_id?: string | null; bid_amount: number },
) {
  return requestFantasy<WaiverClaim>(`/leagues/${leagueId}/waiver-claims`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function cancelWaiverClaim(leagueId: number, claimId: number) {
  return requestFantasy<void>(`/leagues/${leagueId}/waiver-claims/${claimId}`, {
    method: "DELETE",
  });
}

export async function processLeagueWaivers(leagueId: number) {
  return requestFantasy<{ processed_claims: number; successful_claims: number }>(
    `/leagues/${leagueId}/waivers/process`,
    { method: "POST" },
  );
}

export async function listLeagueTrades(leagueId: number, signal?: AbortSignal) {
  return requestFantasy<LeagueTrade[]>(`/leagues/${leagueId}/trades`, { signal });
}

export async function proposeLeagueTrade(
  leagueId: number,
  payload: {
    recipient_team_id: number;
    offered_player_ids: string[];
    requested_player_ids: string[];
    message?: string | null;
  },
) {
  return requestFantasy<LeagueTrade>(`/leagues/${leagueId}/trades`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function actOnLeagueTrade(
  leagueId: number,
  tradeId: number,
  action: "accept" | "reject" | "cancel",
) {
  return requestFantasy<LeagueTrade>(`/leagues/${leagueId}/trades/${tradeId}/${action}`, {
    method: "POST",
  });
}

export async function reviewLeagueTrade(
  leagueId: number,
  tradeId: number,
  action: "approve" | "veto",
) {
  return requestFantasy<LeagueTrade>(
    `/leagues/${leagueId}/trades/${tradeId}/review/${action}`,
    { method: "POST" },
  );
}

export async function updateLeagueDraftOrder(
  leagueId: number,
  payload: {
    teams: {
      team_id: number;
      draft_position: number;
    }[];
  },
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueMember[]>(
    `/leagues/${leagueId}/draft-order`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function getLeagueDraftRoomState(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room`,
    {
      signal,
    },
  );
}

export async function makeLeagueDraftPick(
  leagueId: number,
  playerId: string,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/picks`,
    {
      method: "POST",
      body: JSON.stringify({
        player_id: playerId,
      }),
      signal,
    },
  );
}

export async function makeCommissionerLeagueDraftPick(
  leagueId: number,
  playerId: string,
  fantasyTeamId?: number | null,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/commissioner-picks`,
    {
      method: "POST",
      body: JSON.stringify({
        player_id: playerId,
        fantasy_team_id: fantasyTeamId ?? null,
      }),
      signal,
    },
  );
}

export async function pauseLeagueDraftRoom(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/pause`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function resumeLeagueDraftRoom(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/resume`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function undoLeagueDraftRoomPick(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/picks/latest`,
    {
      method: "DELETE",
      signal,
    },
  );
}

export async function completeLeagueDraftRoom(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/complete`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function resetLeagueDraftRoom(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftRoomState>(
    `/leagues/${leagueId}/draft-room/reset`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function deleteLeagueDraftRoom(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueDraftDeleteResponse>(
    `/leagues/${leagueId}/draft-room`,
    {
      method: "DELETE",
      signal,
    },
  );
}

export async function listLeagueCommissionerRequests(
  leagueId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueCommissionerRequest[]>(
    `/leagues/${leagueId}/requests`,
    {
      signal,
    },
  );
}

export async function createLeagueCommissionerRequest(
  leagueId: number,
  payload: LeagueCommissionerRequestCreate,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueCommissionerRequest>(
    `/leagues/${leagueId}/requests`,
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function updateLeagueCommissionerRequest(
  leagueId: number,
  requestId: number,
  payload: LeagueCommissionerRequestUpdate,
  signal?: AbortSignal,
) {
  return requestFantasy<LeagueCommissionerRequest>(
    `/leagues/${leagueId}/requests/${requestId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function getTeamAnalytics(
  teamId: number,
  signal?: AbortSignal,
) {
  return requestFantasy<TeamAnalytics>(
    `/fantasy/teams/${teamId}/analytics`,
    {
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

export async function listFantasyTeams(
  options: {
    leagueId?: number;
    isUserTeam?: boolean;
  } = {},
  signal?: AbortSignal,
) {
  const parameters = new URLSearchParams();

  if (options.leagueId !== undefined) {
    parameters.set(
      "league_id",
      options.leagueId.toString(),
    );
  }

  if (options.isUserTeam !== undefined) {
    parameters.set(
      "is_user_team",
      String(options.isUserTeam),
    );
  }

  const query = parameters.toString();

  return requestFantasy<FantasyTeamResponse[]>(
    `/fantasy/teams${query ? `?${query}` : ""}`,
    {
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

  const accessToken = await getAccessToken();

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...(accessToken
          ? {
              Authorization: `Bearer ${accessToken}`,
            }
          : {}),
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

  if (response.status === 204) {
    return undefined as T;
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
