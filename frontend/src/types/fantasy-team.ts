export type FantasyScoringFormat =
  | "standard"
  | "half_ppr"
  | "ppr";

export type FantasyDraftType =
  | "snake"
  | "linear";

export type LeagueDraftStatus =
  | "unscheduled"
  | "scheduled"
  | "live"
  | "paused"
  | "complete";

export type LeagueDraftOrderType =
  | "draft_position"
  | "custom"
  | "random";

export type LeagueWaiverRule =
  | "none"
  | "game_time"
  | "weekly"
  | "continuous";

export type LeagueWaiverPriorityRule =
  | "rolling"
  | "reverse_standings"
  | "weekly_standings"
  | "faab_tiebreaker";

export type LeagueSettings = {
  scoring_format: FantasyScoringFormat;
  reception_points: number;
  passing_yards_per_point: number;
  passing_td_points: number;
  interception_points: number;
  rushing_yards_per_point: number;
  rushing_td_points: number;
  receiving_yards_per_point: number;
  receiving_td_points: number;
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
  draft_type: FantasyDraftType;
  draft_rounds: number;
  draft_status: LeagueDraftStatus;
  draft_scheduled_at: string | null;
  draft_pick_seconds: number;
  draft_order_type: LeagueDraftOrderType;
  draft_order_locked: boolean;
  draft_autostart: boolean;
  draft_room_note: string | null;
  use_faab: boolean;
  faab_budget: number | null;
  waiver_rule: LeagueWaiverRule;
  waiver_priority_rule: LeagueWaiverPriorityRule;
  waiver_clear_day: string;
  waiver_clear_time: string;
  dropped_player_waiver_days: number;
  allow_zero_faab_bids: boolean;
  trade_review_hours: number;
  trade_deadline_week: number | null;
  playoff_team_count: number | null;
  playoff_start_week: number | null;
  commissioner_note: string | null;
};

export type FantasyLeagueCreate = {
  name: string;
  season: number;
  provider: string;
  external_league_id: string | null;
  status: string;
} & LeagueSettings;

export type FantasyLeague = {
  id: number;
  name: string;
  season: number;
  provider: string;
  external_league_id: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  commissioner_user_id?: string | null;
  current_user_role?: "commissioner" | "member" | string | null;
  current_user_membership_status?: string | null;
} & LeagueSettings;

export type FantasyLeagueResponse =
  FantasyLeague;

export type FantasyLeagueUpdate = Partial<
  Omit<
    FantasyLeagueCreate,
    "provider" | "external_league_id"
  >
> & {
  provider?: string;
  external_league_id?: string | null;
};

export type TeamAnalytics = {
  team_id: number;
  team_name: string;
  league_id: number;
  season: number;
  season_type: string | null;
  scoring_format: FantasyScoringFormat | string;
  league_settings: Pick<
    LeagueSettings,
    | "team_count"
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
    | "bench_slots"
    | "ir_slots"
    | "draft_type"
    | "draft_rounds"
  >;
  starter_slots: string[];
  bench_slots: string[];
  total_players: number;
  starter_count: number;
  bench_count: number;
  starter_estimated_points: number;
  bench_estimated_points: number;
  total_estimated_points: number;
  estimated_points_label: string;
  starter_completion: {
    filled_starter_slots: number;
    total_starter_slots: number;
    open_starter_slots: number;
    completion_percentage: number;
  };
  open_starter_slot_names: string[];
  position_counts: Record<string, number>;
  starter_counts: Record<string, number>;
  position_needs: Record<string, number>;
  position_strengths: Record<string, number>;
  strongest_position: string | null;
  weakest_position: string | null;
  roster_balance_score: number;
  roster_balance_label: string;
  bench_depth_score: number;
  bench_depth_label: string;
  replacement_levels: Record<string, number>;
  players: unknown[];
};

export type FantasyTeamCreate = {
  league_id: number;
  name: string;
  draft_position?: number | null;
  owner_name: string | null;
  favorite_nfl_team?: string | null;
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
  draft_position?: number | null;
  user_id?: string | null;
  owner_name: string | null;
  favorite_nfl_team?: string | null;
  external_team_id: string | null;
  is_user_team: boolean;
  created_at: string;
  updated_at: string;
};

export type LeagueMember = {
  user_id: string | null;
  display_name: string;
  email: string | null;
  role: string;
  status: string;
  team_id: number | null;
  team_name: string | null;
  draft_position: number | null;
};

export type LeagueInvitationCreate = {
  email: string;
  role?: string;
  send_email?: boolean;
};

export type LeagueInvitationResponse = {
  id: number;
  league_id: number;
  email: string;
  role: string;
  status: string;
  expires_at: string;
  accepted_at: string | null;
  token: string | null;
  invite_url: string | null;
  email_delivery_status: string;
  email_delivery_detail: string | null;
  temporary_token_visible: boolean;
};

export type LeagueInvitationAcceptResponse = {
  league_id: number;
  membership_id: number;
  role: string;
  status: string;
  team_id: number;
  team_name: string;
  draft_position: number | null;
  favorite_nfl_team: string | null;
};

export type LeagueSpot = {
  draft_position: number;
  is_available: boolean;
  team_name: string | null;
};

export type LeagueInvitationPreview = {
  league_id: number;
  league_name: string;
  season: number;
  team_count: number;
  scoring_format: string;
  draft_type: string;
  invited_email: string;
  status: string;
  expires_at: string;
  spots: LeagueSpot[];
};

export type MyLeagueInvitation = {
  token: string;
  league_id: number;
  league_name: string;
  invited_email: string;
  status: string;
  expires_at: string;
};

export type LeagueCommissionerRequestType =
  | "draft"
  | "settings"
  | "roster"
  | "waiver"
  | "trade"
  | "other";

export type LeagueCommissionerRequestStatus =
  | "open"
  | "approved"
  | "declined"
  | "closed";

export type LeagueCommissionerRequest = {
  id: number;
  league_id: number;
  user_id: string;
  display_name: string | null;
  request_type: LeagueCommissionerRequestType | string;
  title: string;
  message: string;
  status: LeagueCommissionerRequestStatus | string;
  commissioner_response: string | null;
  resolved_by_user_id: string | null;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
};

export type LeagueCommissionerRequestCreate = {
  request_type: LeagueCommissionerRequestType;
  title: string;
  message: string;
};

export type LeagueCommissionerRequestUpdate = {
  status: LeagueCommissionerRequestStatus;
  commissioner_response?: string | null;
};

export type LeagueDraftState = {
  league_id: number;
  draft_session_id: number | null;
  draft_status: LeagueDraftStatus | string;
  draft_pick_seconds: number;
  draft_scheduled_at: string | null;
  enter_url: string | null;
  current_overall_pick: number | null;
  current_round: number | null;
  current_pick_in_round: number | null;
  current_draft_spot: number | null;
  current_team_id: number | null;
  current_team_name: string | null;
  current_manager_name: string | null;
};

export type LeagueDraftLaunchResponse = {
  league_id: number;
  draft_session_id: number;
  draft_status: LeagueDraftStatus | string;
  draft_pick_seconds: number;
  draft_scheduled_at: string | null;
  enter_url: string;
};

export type LeagueDraftDeleteResponse = {
  league_id: number;
  deleted_draft_session_id: number;
  deleted_picks: number;
  deleted_roster_rows: number;
  draft_status: LeagueDraftStatus | string;
  league_status: string;
};

export type LeagueDraftTeam = {
  team_id: number;
  team_name: string;
  draft_position: number;
  user_id: string | null;
  manager_name: string | null;
};

export type LeagueDraftCurrentPick = {
  current_overall_pick: number;
  current_round: number;
  current_pick_in_round: number;
  current_team_id: number | null;
  current_team_name: string | null;
  current_draft_spot: number | null;
  current_user_id: string | null;
  current_manager_name: string | null;
  is_my_pick: boolean;
  is_complete: boolean;
};

export type LeagueDraftPick = {
  id: number;
  draft_session_id: number;
  overall_pick: number;
  round: number;
  pick_in_round: number;
  drafting_team_position: number;
  fantasy_team_id: number | null;
  fantasy_team_name: string | null;
  selected_by_user_id: string | null;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  headshot: string | null;
  is_autodraft: boolean;
  created_at: string;
};

export type LeagueDraftRosterSlot = {
  roster_slot: string;
  is_starter: boolean;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  headshot: string | null;
};

export type LeagueDraftRoomTimer = {
  pick_clock_seconds: number;
  started_at: string | null;
  remaining_seconds: number | null;
  is_paused: boolean;
};

export type LeagueDraftRoomState = {
  league_id: number;
  league_name: string;
  draft_session_id: number;
  draft_status: LeagueDraftStatus | string;
  session_status: string;
  draft_type: FantasyDraftType | string;
  team_count: number;
  round_count: number;
  my_team_id: number | null;
  my_draft_position: number | null;
  is_commissioner: boolean;
  current_pick: LeagueDraftCurrentPick;
  timer: LeagueDraftRoomTimer;
  teams: LeagueDraftTeam[];
  picks: LeagueDraftPick[];
  recent_picks: LeagueDraftPick[];
  drafted_player_ids: string[];
  available_players: import("@/types/draft-assistant").DraftBoardPlayer[];
  recommendation: import("@/types/draft-assistant").DraftRecommendationResponse | null;
  my_roster: LeagueDraftRosterSlot[];
};

export type LeagueInvitationAcceptPayload = {
  team_name: string;
  draft_position?: number | null;
  favorite_nfl_team: string | null;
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
  bye_week: number | null;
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
