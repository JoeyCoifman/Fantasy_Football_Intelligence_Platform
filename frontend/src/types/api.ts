export type Team = {
  team_abbr: string;
  team_id: string | null;
  team_name: string;
  team_nick: string | null;
  team_conf: string | null;
  team_division: string | null;
  team_color: string | null;
  team_color2: string | null;
  team_logo_espn: string | null;
  team_wordmark: string | null;
  team_logo_squared: string | null;
};

export type PlayerInjury = {
  availability: string;
  label: string;
  body_part: string | null;
  notes: string | null;
  practice: string | null;
  practice_description: string | null;
  reported_since: string | null;
  days_since_reported: number | null;
  return_timetable: string | null;
  source: string | null;
  checked_at: string | null;
};

export type Player = {
  gsis_id: string;
  display_name: string;
  common_first_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  birth_date?: string | null;
  position_group?: string | null;
  position: string | null;
  height?: string | null;
  weight?: number | null;
  headshot: string | null;
  college_name: string | null;
  college_conference?: string | null;
  jersey_number: number | null;
  rookie_season?: number | null;
  last_season?: number | null;
  latest_team: string | null;
  bye_week?: number | null;
  status?: string | null;
  injury?: PlayerInjury | null;
  years_of_experience?: number | null;
  draft_year?: number | null;
  draft_round?: number | null;
  draft_pick?: number | null;
  draft_team?: string | null;
};

export type PaginatedPlayersResponse = {
  page: number;
  page_size: number;
  total_players: number;
  total_pages: number;
  players: Player[];
};

export type Game = {
  game_id: string;
  season: number;
  game_type: string;
  week: number;
  gameday: string | null;
  weekday: string | null;
  gametime: string | null;

  away_team: string;
  away_score: number | null;
  home_team: string;
  home_score: number | null;

  location: string | null;
  result?: number | null;
  total?: number | null;
  overtime: boolean | null;

  away_rest?: number | null;
  home_rest?: number | null;

  away_moneyline?: number | null;
  home_moneyline?: number | null;
  spread_line?: number | null;
  total_line?: number | null;

  div_game: boolean | null;
  roof: string | null;
  surface: string | null;
  temp: number | null;
  wind: number | null;

  away_qb_id: string | null;
  home_qb_id: string | null;
  away_qb_name: string | null;
  home_qb_name: string | null;

  away_coach: string | null;
  home_coach: string | null;
  referee: string | null;

  stadium_id: string | null;
  stadium: string | null;
};

export type PaginatedGamesResponse = {
  page: number;
  page_size: number;
  total_games: number;
  total_pages: number;
  games: Game[];
};

export type WeeklyStat = {
  weekly_stat_id: number;
  player_id: string;
  game_id: string;
  season: number;
  week: number;
  season_type: string;
  team: string | null;
  opponent_team: string | null;
  position: string | null;

  passing_yards: number | null;
  passing_tds: number | null;
  passing_interceptions: number | null;

  carries: number | null;
  rushing_yards: number | null;
  rushing_tds: number | null;

  targets: number | null;
  receptions: number | null;
  receiving_yards: number | null;
  receiving_tds: number | null;

  kicking_fg_made: number | null;
  kicking_fg_attempts: number | null;
  kicking_fg_missed: number | null;
  kicking_fg_made_0_19: number | null;
  kicking_fg_made_20_29: number | null;
  kicking_fg_made_30_39: number | null;
  kicking_fg_made_40_49: number | null;
  kicking_fg_made_50_59: number | null;
  kicking_fg_made_60_plus: number | null;
  kicking_xp_made: number | null;
  kicking_xp_attempts: number | null;
  kicking_xp_missed: number | null;

  fantasy_points: number | null;
  fantasy_points_ppr: number | null;
};

export type PlayerWeeklyStatsResponse = {
  player_id: string;
  season: number | null;
  total_records: number;
  records: WeeklyStat[];
};

export type SeasonSummary = {
  player_id: string;
  display_name: string;
  position: string | null;
  latest_team: string | null;
  bye_week?: number | null;
  teams: string[];
  season: number;
  season_type: string | null;
  scoring_format: string;
  games_played: number;

  attempts: number;
  completions: number;
  passing_yards: number;
  passing_tds: number;
  passing_interceptions: number;

  carries: number;
  rushing_yards: number;
  rushing_tds: number;

  targets: number;
  receptions: number;
  receiving_yards: number;
  receiving_tds: number;

  total_fantasy_points: number;
  fantasy_points_per_game: number;
};
