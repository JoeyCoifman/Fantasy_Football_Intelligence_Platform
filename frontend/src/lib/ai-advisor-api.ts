import type {
  AIDraftAnalysisRequest,
  AIAdvisorResponse,
  AIAdvisorStatus,
  AIPlayerAnalysisRequest,
  AITradeAnalysisRequest,
} from "@/types/ai-advisor";
import type { PlayerContextResponse } from "@/types/context-engine";
import { getAccessToken } from "@/lib/auth-token";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export async function getAIAdvisorStatus(
  signal?: AbortSignal,
) {
  return requestAI<AIAdvisorStatus>(
    "/ai-advisor/status",
    {
      signal,
    },
  );
}

export async function requestDraftAIAnalysis(
  payload: AIDraftAnalysisRequest,
  signal?: AbortSignal,
) {
  return requestAI<AIAdvisorResponse>(
    "/ai-advisor/draft",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function requestTradeAIAnalysis(
  payload: AITradeAnalysisRequest,
  signal?: AbortSignal,
) {
  return requestAI<AIAdvisorResponse>(
    "/ai-advisor/trade",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function requestPlayerAIAnalysis(
  payload: AIPlayerAnalysisRequest,
  signal?: AbortSignal,
) {
  return requestAI<AIAdvisorResponse>(
    "/ai-advisor/player-analysis",
    {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    },
  );
}

export async function getPlayerContext(
  playerId: string,
  season: number,
  week: number,
  scoringFormat = "ppr",
  signal?: AbortSignal,
) {
  const parameters = new URLSearchParams({
    season: String(season),
    week: String(week),
    scoring_format: scoringFormat,
  });

  return requestAI<PlayerContextResponse>(
    `/context/players/${encodeURIComponent(
      playerId,
    )}?${parameters.toString()}`,
    {
      signal,
    },
  );
}

async function requestAI<T>(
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
  } catch {
    // Fall back to status text below.
  }

  return (
    response.statusText ||
    `AI Advisor request failed with status ${response.status}.`
  );
}
