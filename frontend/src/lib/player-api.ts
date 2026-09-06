import type { PaginatedPlayersResponse } from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

export async function searchPlayers(
  options: {
    season: number;
    search?: string;
    position?: string;
    team?: string;
    pageSize?: number;
    includeTeamDefenses?: boolean;
  },
  signal?: AbortSignal,
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The frontend API address is not configured.",
    );
  }

  const parameters = new URLSearchParams({
    season: options.season.toString(),
    page: "1",
    page_size: String(options.pageSize ?? 50),
    include_team_defenses: String(
      options.includeTeamDefenses ?? true,
    ),
  });

  if (options.search?.trim()) {
    parameters.set("search", options.search.trim());
  }

  if (options.position) {
    parameters.set("position", options.position);
  }

  if (options.team) {
    parameters.set("team", options.team);
  }

  const response = await fetch(
    `${API_BASE_URL}/players?${parameters.toString()}`,
    {
      signal,
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      `Player search failed with status ${response.status}.`,
    );
  }

  return (await response.json()) as PaginatedPlayersResponse;
}
