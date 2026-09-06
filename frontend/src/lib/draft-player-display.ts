import type { DraftBoardPlayer } from "@/types/draft-assistant";

export function getDraftValueLabel(
  player: DraftBoardPlayer,
) {
  if (
    player.projection_available &&
    player.value_source === "2026_projection"
  ) {
    return "2026 Projected PPG";
  }

  if (
    player.value_source === "historical_fallback"
  ) {
    return "Historical fallback";
  }

  return "Fantasy PPG";
}

export function getDraftValueShortLabel(
  player: DraftBoardPlayer,
) {
  if (
    player.projection_available &&
    player.value_source === "2026_projection"
  ) {
    return "Proj. PPG";
  }

  if (
    player.value_source === "historical_fallback"
  ) {
    return "Fallback PPG";
  }

  return "PPG";
}

export function getPrimaryDraftPpg(
  player: DraftBoardPlayer,
) {
  if (
    player.projection_available &&
    player.value_source === "2026_projection" &&
    typeof player.projected_ppg === "number"
  ) {
    return player.projected_ppg;
  }

  return player.fantasy_points_per_game;
}

export function getProjectionStatusLabel(
  player: DraftBoardPlayer,
) {
  if (
    player.projection_available &&
    player.value_source === "2026_projection"
  ) {
    return "2026 Projection";
  }

  if (
    player.value_source === "historical_fallback"
  ) {
    return "Projection unavailable";
  }

  return "Historical";
}

export function getProjectionSourceLabel(
  player: DraftBoardPlayer,
) {
  if (player.projection_source === "2026_upload") {
    return "2026 upload";
  }

  return player.projection_source ?? "N/A";
}

export function formatDraftNumber(
  value: number | null | undefined,
  digits = 2,
) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "-";
  }

  return value.toFixed(digits);
}

export function formatRank(
  value: number | null | undefined,
) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "-";
  }

  return `#${Math.trunc(value)}`;
}

export function formatOptionalText(
  value: string | null | undefined,
) {
  const normalized = value?.trim();

  return normalized || "-";
}

export function formatSignedDraftNumber(
  value: number | null | undefined,
  digits = 2,
) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "-";
  }

  const prefix = value > 0 ? "+" : "";

  return `${prefix}${value.toFixed(digits)}`;
}

export function formatAdpValue(
  player: DraftBoardPlayer,
) {
  return formatDraftNumber(player.adp, 1);
}

export function getAdpSignal(
  player: DraftBoardPlayer,
) {
  if (
    typeof player.adp_difference !== "number" ||
    !Number.isFinite(player.adp_difference)
  ) {
    return null;
  }

  const value = Math.abs(player.adp_difference);

  if (value < 1) {
    return "Market aligned";
  }

  if (player.adp_difference > 0) {
    return `Value +${value.toFixed(1)} spots`;
  }

  return `Possible reach ${value.toFixed(1)} spots`;
}

export function getHistoricalComparisonLabel(
  player: DraftBoardPlayer,
) {
  if (
    player.value_source === "2026_projection" ||
    player.value_source === "historical_fallback"
  ) {
    return "2025 Actual";
  }

  return "Historical PPG";
}

export function getProjectionDelta(
  player: DraftBoardPlayer,
) {
  const projected = player.projected_ppg;
  const historical =
    player.historical_ppg ?? player.previous_season_ppg;

  if (
    typeof projected !== "number" ||
    typeof historical !== "number" ||
    !Number.isFinite(projected) ||
    !Number.isFinite(historical)
  ) {
    return null;
  }

  return projected - historical;
}
