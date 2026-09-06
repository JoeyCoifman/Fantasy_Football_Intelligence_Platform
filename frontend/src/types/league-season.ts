export type LineupPlayer = {
  player_id: string;
  display_name: string;
  position: string | null;
  nfl_team: string | null;
  headshot: string | null;
  slot: string;
  is_starter: boolean;
  is_locked: boolean;
  fantasy_points: number;
};

export type LeagueLineup = {
  league_id: number;
  team_id: number;
  team_name: string;
  season: number;
  week: number;
  players: LineupPlayer[];
  starter_points: number;
  is_final: boolean;
};

export type MatchupTeam = {
  team_id: number;
  team_name: string;
  manager_name: string | null;
  score: number;
  lineup: Array<{
    player_id: string;
    display_name: string;
    position: string | null;
    nfl_team: string | null;
    slot: string;
    fantasy_points: number;
  }>;
};

export type LeagueMatchup = {
  id: number;
  league_id: number;
  season: number;
  week: number;
  matchup_type: string;
  playoff_round: string | null;
  status: string;
  team_a: MatchupTeam;
  team_b: MatchupTeam;
  winner_team_id: number | null;
  is_tie: boolean;
  finalized_at: string | null;
};

export type LeagueStanding = {
  rank: number;
  team_id: number;
  team_name: string;
  manager_name: string | null;
  wins: number;
  losses: number;
  ties: number;
  points_for: number;
  points_against: number;
  winning_percentage: number;
  waiver_priority: number;
  faab_remaining: number;
  playoff_seed: number | null;
};

export type LeagueActivity = {
  id: number;
  transaction_type: string;
  status: string;
  team_id: number | null;
  secondary_team_id: number | null;
  player_id: string | null;
  related_player_id: string | null;
  summary: string;
  details: Record<string, unknown>;
  created_at: string;
};

export type LeagueOverview = {
  league_id: number;
  current_week: number;
  season_status: string;
  current_matchup: LeagueMatchup | null;
  standings: LeagueStanding[];
  recent_activity: LeagueActivity[];
  pending_waiver_claims: number;
  pending_trades: number;
  unread_notifications: number;
  champion_team_id: number | null;
};

export type LeaguePlayerAvailability = {
  player_id: string;
  display_name: string;
  position: string | null;
  nfl_team: string | null;
  headshot: string | null;
  availability: "rostered" | "waivers" | "free_agent" | string;
  fantasy_team_id: number | null;
  fantasy_team_name: string | null;
  waivers_until: string | null;
  can_add: boolean;
  can_claim: boolean;
};

export type WaiverClaim = {
  id: number;
  league_id: number;
  team_id: number;
  user_id: string;
  player_id: string;
  player_display_name: string | null;
  player_position: string | null;
  player_headshot: string | null;
  drop_player_id: string | null;
  drop_player_display_name: string | null;
  bid_amount: number;
  priority_at_submit: number;
  status: string;
  process_at: string;
  failure_reason: string | null;
  processed_at: string | null;
  created_at: string;
};

export type LeagueTrade = {
  id: number;
  league_id: number;
  proposer_team_id: number;
  proposer_team_name: string;
  recipient_team_id: number;
  recipient_team_name: string;
  proposed_by_user_id: string;
  status: string;
  message: string | null;
  accepted_at: string | null;
  review_expires_at: string | null;
  resolved_by_user_id: string | null;
  resolved_at: string | null;
  created_at: string;
  assets: Array<{
    player_id: string;
    display_name: string;
    position: string | null;
    from_team_id: number;
    to_team_id: number;
  }>;
};

export type PlayoffState = {
  league_id: number;
  season: number;
  status: string;
  playoff_team_count: number;
  seeded_at: string | null;
  champion_team_id: number | null;
  runner_up_team_id: number | null;
  matchups: LeagueMatchup[];
};
