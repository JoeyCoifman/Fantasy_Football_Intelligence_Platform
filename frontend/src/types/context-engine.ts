export type ContextAvailability =
  | "available"
  | "partial"
  | "unavailable";

export type TrendDirection =
  | "up"
  | "down"
  | "stable"
  | "insufficient_data";

export type MatchupRating =
  | "excellent"
  | "favorable"
  | "neutral"
  | "difficult"
  | "very_difficult"
  | "unknown";

export type PlayerContextResponse = {
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  season: number;
  week: number;
  scoring_format: string;
  game: {
    available: boolean;
    opponent: string | null;
    home_away: "home" | "away" | "unknown";
    is_bye_week: boolean | null;
  };
  venue: {
    availability: ContextAvailability;
    environment: string;
    surface: string | null;
  };
  weather: {
    availability: ContextAvailability;
    temperature_f: number | null;
    wind_mph: number | null;
    impact: string;
    notes: string[];
  };
  usage: {
    availability: ContextAvailability;
    games_analyzed: number;
    fantasy_points_per_game: number | null;
    attempts_per_game: number | null;
    carries_per_game: number | null;
    targets_per_game: number | null;
    receptions_per_game: number | null;
    recent_three_game_ppg: number | null;
    previous_three_game_ppg: number | null;
    fantasy_trend: TrendDirection;
    workload_trend: TrendDirection;
  };
  defensive_matchup: {
    availability: ContextAvailability;
    opponent: string | null;
    position: string | null;
    opponent_points_allowed_per_game: number | null;
    league_average_points_allowed: number | null;
    difference_from_league_average: number | null;
    matchup_rating: MatchupRating;
  };
  context_availability: ContextAvailability;
  warnings: string[];
};
