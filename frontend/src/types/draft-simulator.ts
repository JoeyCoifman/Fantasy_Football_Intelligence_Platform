import type {
  DraftBoardPlayer,
  DraftRecommendationResponse,
  ScoringFormat,
  SupportedDraftPosition,
} from "@/types/draft-assistant";

export type DraftSimulationStatus =
  | "active"
  | "completed"
  | "cancelled";

export type DraftSimulationPickSource =
  | "user"
  | "cpu";

export type DraftSimulationDraftDirection =
  | "forward"
  | "reverse";

export type DraftSimulationCreate = {
  league_id: number;
  user_team_id: number | null;
  name: string;
  season: number;
  draft_position: number;
};

export type DraftSimulationPick = {
  id: number;
  simulation_id: number;
  player_id: string;
  display_name: string | null;
  position: SupportedDraftPosition | string | null;
  nfl_team: string | null;
  bye_week: number | null;
  fantasy_team_number: number;
  round: number;
  pick_in_round: number;
  overall_pick: number;
  is_user_pick: boolean;
  pick_source: DraftSimulationPickSource;
  created_at: string;
};

export type DraftSimulationTeamRosterPlayer = {
  player_id: string;
  display_name: string;
  position: SupportedDraftPosition | string | null;
  nfl_team: string | null;
  bye_week: number | null;
  round: number;
  overall_pick: number;
};

export type DraftSimulationTeamState = {
  fantasy_team_number: number;
  is_user_team: boolean;
  total_players: number;
  position_counts: Record<string, number>;
  players: DraftSimulationTeamRosterPlayer[];
};

export type DraftSimulationLeagueContext = {
  league_id: number;
  league_name: string;
  season: number;
  scoring_format: ScoringFormat | string;
  team_count: number;
  qb_slots: number;
  rb_slots: number;
  wr_slots: number;
  te_slots: number;
  flex_slots: number;
  superflex_slots: number;
  dst_slots: number;
  bench_slots: number;
  ir_slots: number;
  draft_type: string;
  draft_rounds: number;
};

export type DraftSimulationTurnState = {
  round: number;
  pick_in_round: number;
  overall_pick: number;
  fantasy_team_number: number;
  is_user_turn: boolean;
  draft_direction: DraftSimulationDraftDirection;
};

export type DraftSimulationProgress = {
  completed_picks: number;
  total_picks: number;
  remaining_picks: number;
  completion_percentage: number;
};

export type DraftSimulationCPUDecision = {
  fantasy_team_number: number;
  selected_player_id: string;
  selected_player_name: string | null;
  position: SupportedDraftPosition | string | null;
  base_draft_score: number;
  roster_need_adjustment: number;
  random_variation: number;
  final_simulation_score: number;
  reason: string;
};

export type DraftSimulationState = {
  id: number;
  league_id: number;
  user_team_id: number | null;
  name: string;
  season: number;
  draft_position: number;
  current_round: number;
  current_pick: number;
  overall_pick: number;
  status: DraftSimulationStatus;
  created_at: string;
  updated_at: string;
  league: DraftSimulationLeagueContext;
  current_turn: DraftSimulationTurnState | null;
  progress: DraftSimulationProgress;
  picks: DraftSimulationPick[];
  teams: DraftSimulationTeamState[];
  user_team: DraftSimulationTeamState | null;
  drafted_player_ids: string[];
};

export type DraftSimulationCreateResponse = {
  simulation: DraftSimulationState;
  message: string;
};

export type DraftSimulationAdvanceResponse = {
  simulation: DraftSimulationState;
  cpu_picks_made: number;
  cpu_decisions: DraftSimulationCPUDecision[];
  reached_user_turn: boolean;
  draft_completed: boolean;
};

export type DraftSimulationUserPickResponse = {
  simulation: DraftSimulationState;
  pick: DraftSimulationPick;
  message: string;
};

export type DraftSimulationRecommendationResponse = {
  simulation_id: number;
  is_user_turn: boolean;
  recommendation: DraftRecommendationResponse | null;
  message: string | null;
};

export type DraftSimulationSummary = {
  simulation_id: number;
  name: string;
  league_id: number;
  season: number;
  draft_position: number;
  status: DraftSimulationStatus;
  total_picks: number;
  user_pick_count: number;
  user_roster: DraftSimulationTeamState | null;
  created_at: string;
  updated_at: string;
};

export type DraftSimulationGrade = {
  simulation_id: number;
  grade: "A" | "B" | "C" | "D" | "F" | string;
  score: number;
  starter_completion_score: number;
  roster_balance_score: number;
  roster_completion_score: number;
  biggest_remaining_need: string | null;
  note: string;
};

export type OpponentStyle =
  | "balanced"
  | "best_player"
  | "rb_heavy"
  | "wr_heavy"
  | "early_qb"
  | "late_qb"
  | "zero_rb"
  | "user"
  | string;

export type OpponentStyles = Record<string, OpponentStyle>;

export type DraftSimulationAvailablePlayer =
  DraftBoardPlayer;
