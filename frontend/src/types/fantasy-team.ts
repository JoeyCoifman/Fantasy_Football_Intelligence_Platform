export type FantasyScoringFormat =
  | "standard"
  | "ppr";

export type FantasyLeagueCreate = {
  name: string;
  season: number;
  provider: string;
  external_league_id: string | null;
  scoring_format: FantasyScoringFormat;
  team_count: number | null;
  status: string;
};

export type FantasyLeagueUpdate = Partial<
  Omit<FantasyLeagueCreate, "season">
>;

export type FantasyLeagueResponse = {
  id: number;
  name: string;
  season: number;
  provider: string;
  external_league_id: string | null;
  scoring_format: FantasyScoringFormat | string;
  team_count: number | null;
  status: string;
  created_at: string;
  updated_at: string;
};

export type FantasyTeamCreate = {
  league_id: number;
  name: string;
  owner_name: string | null;
  external_team_id: string | null;
  is_user_team: boolean;
};

export type FantasyTeamUpdate = Partial<
  FantasyTeamCreate
>;

export type FantasyTeamResponse = {
  id: number;
  league_id: number;
  name: string;
  owner_name: string | null;
  external_team_id: string | null;
  is_user_team: boolean;
  created_at: string;
  updated_at: string;
};

export type FantasyRosterPlayerCreate = {
  player_id: string;
  roster_slot: string;
  is_starter: boolean;
};

export type FantasyRosterPlayerResponse = {
  id: number;
  fantasy_team_id: number;
  player_id: string;
  roster_slot: string;
  is_starter: boolean;
  acquired_at: string | null;
  created_at: string;
  updated_at: string;
  display_name: string | null;
  position: string | null;
  latest_team: string | null;
  headshot: string | null;
};

export type FantasyTeamDetailResponse = {
  team: FantasyTeamResponse;
  league: FantasyLeagueResponse;
  roster: FantasyRosterPlayerResponse[];
  total_players: number;
  starter_count: number;
  bench_count: number;
  open_starter_slots: number;
  position_counts: Record<string, number>;
};
