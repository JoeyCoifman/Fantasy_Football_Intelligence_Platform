import type { AIAdvisorResponse } from "@/types/ai-advisor";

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

export type TradeRecommendationSource =
  | "algorithm"
  | "ai_override";

export type TradeAIAgreement =
  | "agree"
  | "disagree"
  | "uncertain"
  | "not_applicable";

export type TradeFinalAction =
  | "accept"
  | "reject"
  | "hold";

export type TradeAlgorithmVerdict =
  | "ACCEPT"
  | "LEAN_ACCEPT"
  | "NEUTRAL"
  | "LEAN_REJECT"
  | "REJECT";

export type PlayerSeasonSummary = {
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
  league_id?: number | null;
  week?: number;
  team_context?: Record<string, unknown>;
  include_ai?: boolean;
  fantasy_team_id?: number | null;
};

export type TradeRosterImpact = {
  available: boolean;
  unavailable_reason: string | null;
  raw_value_delta: number;
  replacement_adjustment: number | null;
  starter_impact: number | null;
  position_need_adjustment: number | null;
  depth_impact: number | null;
  net_roster_impact: number | null;
  pre_trade_starter_value: number | null;
  post_trade_starter_value: number | null;
  pre_trade_depth_value: number | null;
  post_trade_depth_value: number | null;
};

export type TradeAnalyzeResponse = {
  season: number;
  season_type: string | null;
  scoring_format: string;
  replacement_levels: Record<string, number>;
  team_a: TradeSideResult;
  team_b: TradeSideResult;
  value_difference: number;
  raw_value_sent: number;
  raw_value_received: number;
  raw_value_delta: number;
  raw_value_delta_percent: number;
  fairness_score: number;
  trade_balance_score: number;
  trade_balance_label: string;
  roster_impact: TradeRosterImpact;
  recommendation: TradeRecommendation;
  winning_side: WinningSide;
  summary: string;
  algorithm_verdict: TradeAlgorithmVerdict;
  algorithm_action: TradeFinalAction;
  deterministic_reasons: string[];
  final_action?: TradeFinalAction | null;
  final_verdict?: TradeAlgorithmVerdict | null;
  ai_verdict?: TradeAlgorithmVerdict | null;
  ai_agreement?: TradeAIAgreement | null;
  ai_confidence?: number | null;
  ai_override_applied?: boolean;
  recommendation_source?: TradeRecommendationSource;
  final_verdict_source?: TradeRecommendationSource;
  final_summary?: string | null;
  ai_analysis?: AIAdvisorResponse | null;
  ai_status?: string | null;
};
