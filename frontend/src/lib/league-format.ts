import type {
  FantasyLeague,
  FantasyLeagueCreate,
  FantasyLeagueUpdate,
} from "@/types/fantasy-team";

export const DEFAULT_NATIVE_LEAGUE: FantasyLeagueCreate = {
  name: "Home League",
  season: 2026,
  provider: "manual",
  external_league_id: null,
  status: "active",
  scoring_format: "ppr",
  reception_points: 1,
  passing_yards_per_point: 25,
  passing_td_points: 4,
  interception_points: -2,
  rushing_yards_per_point: 10,
  rushing_td_points: 6,
  receiving_yards_per_point: 10,
  receiving_td_points: 6,
  team_count: 12,
  qb_slots: 1,
  rb_slots: 2,
  wr_slots: 2,
  te_slots: 1,
  flex_slots: 1,
  superflex_slots: 0,
  dst_slots: 1,
  bench_slots: 7,
  ir_slots: 0,
  draft_type: "snake",
  draft_rounds: 15,
  draft_status: "unscheduled",
  draft_scheduled_at: null,
  draft_pick_seconds: 90,
  draft_order_type: "draft_position",
  draft_order_locked: false,
  draft_autostart: false,
  draft_room_note: null,
  use_faab: false,
  faab_budget: null,
  waiver_rule: "game_time",
  waiver_priority_rule: "rolling",
  waiver_clear_day: "wednesday",
  waiver_clear_time: "03:00",
  dropped_player_waiver_days: 2,
  allow_zero_faab_bids: true,
  trade_review_hours: 48,
  trade_deadline_week: 12,
  playoff_team_count: null,
  playoff_start_week: null,
  commissioner_note: null,
};

export function formatScoringFormat(
  scoringFormat: string,
) {
  if (scoringFormat === "standard") {
    return "Standard";
  }

  if (scoringFormat === "half_ppr") {
    return "Half PPR";
  }

  return "PPR";
}

export function formatDraftType(
  draftType: string,
) {
  return draftType === "linear" ? "Linear" : "Snake";
}

export function formatLeagueStatus(
  status: string,
) {
  return status
    .split("_")
    .filter(Boolean)
    .map(
      (word) =>
        `${word[0]?.toUpperCase() ?? ""}${word.slice(1)}`,
    )
    .join(" ");
}

export function countStarterSlots(
  league: Pick<
    FantasyLeague,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
  >,
) {
  return (
    league.qb_slots +
    league.rb_slots +
    league.wr_slots +
    league.te_slots +
    league.flex_slots +
    league.superflex_slots +
    league.dst_slots +
    1
  );
}

export function formatRosterSummary(
  league: Pick<
    FantasyLeague,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
    | "bench_slots"
    | "ir_slots"
  >,
) {
  return [
    ["QB", league.qb_slots],
    ["RB", league.rb_slots],
    ["WR", league.wr_slots],
    ["TE", league.te_slots],
    ["FLEX", league.flex_slots],
    ["SUPERFLEX", league.superflex_slots],
    ["DST", league.dst_slots],
    ["K", 1],
    ["Bench", league.bench_slots],
    ["IR", league.ir_slots],
  ]
    .filter(([, count]) => Number(count) > 0)
    .map(([label, count]) => `${count} ${label}`)
    .join(" / ");
}

export function toLeagueUpdate(
  league: FantasyLeagueUpdate,
): FantasyLeagueUpdate {
  return {
    name: league.name,
    season: league.season,
    scoring_format: league.scoring_format,
    reception_points: league.reception_points,
    passing_yards_per_point:
      league.passing_yards_per_point,
    passing_td_points: league.passing_td_points,
    interception_points: league.interception_points,
    rushing_yards_per_point:
      league.rushing_yards_per_point,
    rushing_td_points: league.rushing_td_points,
    receiving_yards_per_point:
      league.receiving_yards_per_point,
    receiving_td_points:
      league.receiving_td_points,
    team_count: league.team_count,
    qb_slots: league.qb_slots,
    rb_slots: league.rb_slots,
    wr_slots: league.wr_slots,
    te_slots: league.te_slots,
    flex_slots: league.flex_slots,
    superflex_slots: league.superflex_slots,
    dst_slots: league.dst_slots,
    bench_slots: league.bench_slots,
    ir_slots: league.ir_slots,
    draft_type: league.draft_type,
    draft_rounds: league.draft_rounds,
    draft_scheduled_at: league.draft_scheduled_at,
    draft_pick_seconds: league.draft_pick_seconds,
    draft_order_type: league.draft_order_type,
    draft_autostart: league.draft_autostart,
    draft_room_note: league.draft_room_note,
    use_faab: league.use_faab,
    faab_budget: league.use_faab
      ? league.faab_budget
      : null,
    waiver_rule: league.waiver_rule,
    waiver_priority_rule: league.waiver_priority_rule,
    waiver_clear_day: league.waiver_clear_day,
    waiver_clear_time: league.waiver_clear_time,
    dropped_player_waiver_days:
      league.dropped_player_waiver_days,
    allow_zero_faab_bids: league.allow_zero_faab_bids,
    trade_review_hours: league.trade_review_hours,
    trade_deadline_week: league.trade_deadline_week,
    playoff_team_count: league.playoff_team_count,
    playoff_start_week: league.playoff_start_week,
    commissioner_note: league.commissioner_note,
  };
}

export function getReadableErrorMessage(
  error: unknown,
  fallback = "League request failed.",
) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return fallback;
}

export function isAbortError(error: unknown) {
  return (
    error instanceof DOMException &&
    error.name === "AbortError"
  );
}

export function clampInteger(
  value: number,
  min: number,
  max: number,
) {
  if (!Number.isFinite(value)) {
    return min;
  }

  return Math.min(max, Math.max(min, Math.trunc(value)));
}
