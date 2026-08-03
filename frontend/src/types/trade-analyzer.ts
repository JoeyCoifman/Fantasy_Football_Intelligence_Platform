export type ScoringFormat = "standard" | "ppr";

export type TradeRecommendation =
  | "STRONGLY_FAVOURS_TEAM_A"
  | "SLIGHTLY_FAVOURS_TEAM_A"
  | "FAIR"
  | "SLIGHTLY_FAVOURS_TEAM_B"
  | "STRONGLY_FAVOURS_TEAM_B";

export type WinningSide =
  | "TEAM_A"
  | "TEAM_B"
  | "EVEN";

export type PlayerSeasonSummary = {
  player_id: string;
  display_name: string;
  position: string | null;
  latest_team: string | null;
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

export type TradePlayerValue = {
  player: PlayerSeasonSummary;
  trade_value: number;
  base_value: number;
  replacement_level: number;
  value_over_replacement: number;
  reliability_multiplier: number;
  workload_bonus: number;
  elite_player_premium: number;
  explanation: string;
};

export type TradeSideResult = {
  players: TradePlayerValue[];
  total_value: number;
  average_value: number;
  position_totals: Record<string, number>;
};

export type TradeAnalyzeRequest = {
  team_a_player_ids: string[];
  team_b_player_ids: string[];
  season: number;
  season_type: string | null;
  scoring_format: ScoringFormat;
};

export type TradeAnalyzeResponse = {
  season: number;
  season_type: string | null;
  scoring_format: string;
  replacement_levels: Record<string, number>;
  team_a: TradeSideResult;
  team_b: TradeSideResult;
  value_difference: number;
  fairness_score: number;
  recommendation: TradeRecommendation;
  winning_side: WinningSide;
  summary: string;
};
