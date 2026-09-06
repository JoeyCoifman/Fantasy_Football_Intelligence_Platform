import type {
  DraftSimulationAdvanceResponse,
  DraftSimulationCreate,
  DraftSimulationCreateResponse,
  DraftSimulationGrade,
  DraftSimulationRecommendationResponse,
  DraftSimulationState,
  DraftSimulationSummary,
  DraftSimulationUserPickResponse,
  OpponentStyles,
} from "@/types/draft-simulator";
import { getAccessToken } from "@/lib/auth-token";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export async function createDraftSimulation(
  payload: DraftSimulationCreate,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationCreateResponse>(
    "/draft-simulator",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function getDraftSimulation(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationState>(
    `/draft-simulator/${simulationId}`,
    {
      signal,
    },
  );
}

export async function advanceDraftSimulation(
  simulationId: number,
  maxCpuPicks = 100,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationAdvanceResponse>(
    `/draft-simulator/${simulationId}/advance`,
    {
      method: "POST",
      body: JSON.stringify({
        max_cpu_picks: maxCpuPicks,
      }),
      signal,
    },
  );
}

export async function draftSimulationPlayer(
  simulationId: number,
  playerId: string,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationUserPickResponse>(
    `/draft-simulator/${simulationId}/pick`,
    {
      method: "POST",
      body: JSON.stringify({
        player_id: playerId,
      }),
      signal,
    },
  );
}

export async function getDraftSimulationRecommendation(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationRecommendationResponse>(
    `/draft-simulator/${simulationId}/recommendation`,
    {
      signal,
    },
  );
}

export async function undoDraftSimulationPick(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationState>(
    `/draft-simulator/${simulationId}/undo`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function resetDraftSimulation(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationState>(
    `/draft-simulator/${simulationId}/reset`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function cancelDraftSimulation(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationState>(
    `/draft-simulator/${simulationId}/cancel`,
    {
      method: "POST",
      signal,
    },
  );
}

export async function getDraftSimulationSummary(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationSummary>(
    `/draft-simulator/${simulationId}/summary`,
    {
      signal,
    },
  );
}

export async function getDraftSimulationGrade(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<DraftSimulationGrade>(
    `/draft-simulator/${simulationId}/grade`,
    {
      signal,
    },
  );
}

export async function getDraftSimulationOpponents(
  simulationId: number,
  signal?: AbortSignal,
) {
  return requestDraftSimulator<OpponentStyles>(
    `/draft-simulator/${simulationId}/opponents`,
    {
      signal,
    },
  );
}

async function requestDraftSimulator<T>(
  path: string,
  init: RequestInit = {},
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  const accessToken = await getAccessToken();
  if (!accessToken) {
    throw new Error("Authentication required.");
  }

  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${accessToken}`,
        ...init.headers,
      },
    },
  );

  if (!response.ok) {
    throw new Error(
      await readErrorMessage(response),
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
    // Fall back to status text below.
  }

  return (
    response.statusText ||
    `Draft simulator request failed with status ${response.status}.`
  );
}
