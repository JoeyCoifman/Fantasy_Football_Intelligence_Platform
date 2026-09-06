import type { AIAdvisorResponse } from "@/types/ai-advisor";

export type ScoringFormat =
  | "standard"
  | "half_ppr"
  | "ppr";

export type SupportedDraftPosition =
  | "QB"
  | "RB"
  | "WR"
  | "TE"
  | "DST"
  | "K";

export type DraftType = "snake" | "linear";

export type DraftSessionStatus =
  | "in_progress"
  | "complete";

export type RecommendationTypeCode =
  | "BEST_OVERALL_VALUE"
  | "BIGGEST_TEAM_NEED"
  | "POSITIONAL_SCARCITY"
  | "SAFE_VALUE"
  | "BALANCED_PICK";

export type RecommendationSource =
  | "algorithm"
  | "ai_override";

export type DraftValueSource =
  | "historical"
  | "historical_fallback"
  | "2026_projection"
  | string;

export type PositionNeed = {
  position: SupportedDraftPosition;
  required_starters: number;
  current_starters: number;
  current_total: number;
  open_starter_slots: number;
  need_score: number;
};

export type DraftBoardPlayer = {
  rank: number;
  player_id: string;
  display_name: string;
  headshot: string | null;
  position: SupportedDraftPosition | null;
  team: string | null;
  bye_week?: number | null;
  games_played: number;
  fantasy_points_per_game: number;
  replacement_level: number;
  value_over_replacement: number;
  reliability_multiplier: number;
  workload_bonus: number;
  elite_player_premium: number;
  base_draft_value: number;
  roster_need_bonus: number;
  positional_scarcity_bonus: number;
  positional_overload_penalty: number;
  round_strategy_adjustment: number;
  draft_score: number;
  projected_ppg?: number | null;
  projection_available?: boolean;
  projection_source?: string | null;
  historical_ppg?: number | null;
  previous_season_ppg?: number | null;
  value_source?: DraftValueSource;
  overall_rank?: number | null;
  tier?: number | null;
  position_rank?: string | null;
  adp?: number | null;
  adp_difference?: number | null;
  explanation: string;
};

export type DraftBoardResponse = {
  season: number;
  scoring_format: ScoringFormat;
  total_players: number;
  replacement_levels: Partial<Record<
    SupportedDraftPosition,
    number
  >>;
  players: DraftBoardPlayer[];
};

export type DraftRecommendationRequest = {
  team_id: number | null;
  league_id?: number | null;
  season: number;
  scoring_format: ScoringFormat;
  drafted_player_ids: string[];
  round: number;
  pick: number;
  round_count: number;
  week?: number | null;
  include_ai?: boolean;
  is_user_turn?: boolean;
};

export type DraftRecommendationType = {
  code: RecommendationTypeCode;
  label: string;
};

export type DraftRecommendationScoreBreakdown = {
  player_value: number;
  roster_need_bonus: number;
  positional_scarcity_bonus: number;
  round_strategy_adjustment: number;
  positional_overload_penalty: number;
  final_draft_score: number;
};

export type DraftRecommendationTeamContext = {
  roster_counts: Record<
    SupportedDraftPosition,
    number
  >;
  strongest_position: SupportedDraftPosition | null;
  weakest_position: SupportedDraftPosition | null;
  biggest_need: SupportedDraftPosition | null;
  starter_completion: string;
  bench_depth_label: string;
  open_starter_slots: number;
  estimated_team_points: number;
};

export type DraftNextBestComparison = {
  recommended_player_name: string;
  alternative_player_name: string | null;
  recommended_player_value: number;
  alternative_player_value: number | null;
  recommended_roster_need_bonus: number;
  alternative_roster_need_bonus: number | null;
  recommended_scarcity_bonus: number;
  alternative_scarcity_bonus: number | null;
  recommended_overload_penalty: number;
  alternative_overload_penalty: number | null;
  recommended_final_score: number;
  alternative_final_score: number | null;
  explanation: string;
};

export type DraftRecommendationResponse = {
  season: number;
  scoring_format: ScoringFormat;
  round: number;
  pick: number;
  recommended_player: DraftBoardPlayer;
  final_recommended_player?: DraftBoardPlayer | null;
  recommendation_source?: RecommendationSource;
  ai_override_reason?: string | null;
  alternatives: DraftBoardPlayer[];
  best_available: DraftBoardPlayer[];
  position_needs: PositionNeed[];
  roster_counts: Record<
    SupportedDraftPosition,
    number
  >;
  replacement_levels: Partial<Record<
    SupportedDraftPosition,
    number
  >>;
  score_breakdown: DraftRecommendationScoreBreakdown;
  team_context: DraftRecommendationTeamContext;
  recommendation_type: DraftRecommendationType;
  reason_points: string[];
  next_best_comparison: DraftNextBestComparison;
  reason: string;
  ai_analysis?: AIAdvisorResponse | null;
  ai_status?: string | null;
};

export type DraftSessionCreate = {
  league_name: string;
  user_team_name: string;
  name: string | null;
  season: number;
  scoring_format: ScoringFormat;
  team_count: number;
  round_count: number;
  draft_position: number;
  draft_type: DraftType;
  qb_slots: number;
  rb_slots: number;
  wr_slots: number;
  te_slots: number;
  flex_slots: number;
  superflex_slots: number;
  dst_slots: number;
  bench_slots: number;
  ir_slots: number;
  draft_pick_seconds: number;
  fantasy_team_id: number | null;
  use_existing_fantasy_team: boolean;
};

export type DraftSessionSummary = {
  id: number;
  league_id: number | null;
  fantasy_team_id: number | null;
  name: string;
  season: number;
  scoring_format: ScoringFormat;
  team_count: number;
  round_count: number;
  draft_position: number;
  draft_type: DraftType;
  qb_slots: number;
  rb_slots: number;
  wr_slots: number;
  te_slots: number;
  flex_slots: number;
  superflex_slots: number;
  dst_slots: number;
  bench_slots: number;
  ir_slots: number;
  draft_pick_seconds: number;
  current_overall_pick: number;
  current_pick_started_at: string | null;
  paused_remaining_seconds: number | null;
  status: DraftSessionStatus;
  created_at: string;
  updated_at: string;
};

export type DraftPickResponse = {
  id: number;
  draft_session_id: number;
  overall_pick: number;
  round: number;
  pick_in_round: number;
  drafting_team_position: number;
  fantasy_team_id: number | null;
  fantasy_team_name: string | null;
  fantasy_team_manager_name: string | null;
  player_id: string;
  is_user_pick: boolean;
  created_at: string;
  display_name: string;
  headshot: string | null;
  position: SupportedDraftPosition | null;
  team: string | null;
  estimated_ppr: number;
};

export type DraftPickCreate = {
  player_id: string;
  is_user_pick: boolean;
};

export type DraftPickState = {
  current_round: number;
  overall_pick: number;
  pick_in_round: number;
  team_currently_selecting: number | null;
  team_currently_selecting_name: string | null;
  manager_currently_selecting_name: string | null;
  user_next_pick: number | null;
  selections_until_user_turn: number | null;
  is_user_turn: boolean;
  is_complete: boolean;
};

export type DraftRosterSlot = {
  roster_slot: string;
  is_starter: boolean;
  player: DraftBoardPlayer | null;
};

export type DraftRosterSummary = {
  slots: DraftRosterSlot[];
  total_estimated_ppr: number;
  draft_score: number;
  draft_grade: string;
  drafted_player_count: number;
  starter_count: number;
  bench_count: number;
  starter_slots_filled: number;
  bench_slots_filled: number;
  strongest_position: SupportedDraftPosition | null;
  weakest_position: SupportedDraftPosition | null;
  position_needs: PositionNeed[];
};

export type DraftLeagueTeamGrade = {
  fantasy_team_id: number;
  team_name: string;
  manager_name: string | null;
  draft_position: number | null;
  drafted_player_count: number;
  starter_slots_filled: number;
  starter_count: number;
  bench_slots_filled: number;
  bench_count: number;
  total_estimated_ppr: number;
  draft_score: number;
  draft_grade: string;
};

export type DraftSessionDetailResponse = {
  session: DraftSessionSummary;
  pick_state: DraftPickState;
  picks: DraftPickResponse[];
  drafted_player_ids: string[];
  recommendation: DraftRecommendationResponse | null;
  board: DraftBoardResponse | null;
  user_roster: DraftRosterSummary;
  league_team_grades: DraftLeagueTeamGrade[];
};

export type DraftSessionListResponse = {
  sessions: DraftSessionSummary[];
};
