export type PlayerSearchResult = {
  gsis_id: string;
  display_name: string;
  position: string | null;
  latest_team: string | null;
  bye_week: number | null;
  headshot: string | null;
};

export type PaginatedPlayersResponse = {
  page: number;
  page_size: number;
  total_players: number;
  total_pages: number;
  players: PlayerSearchResult[];
};
