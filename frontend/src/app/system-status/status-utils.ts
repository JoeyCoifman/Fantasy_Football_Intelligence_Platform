import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock3,
  HelpCircle,
  RefreshCw,
  type LucideIcon,
} from "lucide-react";

import type {
  DatasetDefinition,
  DatasetStatusResponse,
  SyncStatus,
  SystemHealth,
} from "./types";

export const STATUS_REFRESH_INTERVAL_MS = 60_000;
export const HISTORY_REFRESH_INTERVAL_MS = 5 * 60_000;

export const DATASET_DEFINITIONS: DatasetDefinition[] = [
  {
    key: "teams",
    label: "Teams",
    aliases: ["teams"],
  },
  {
    key: "players",
    label: "Players",
    aliases: ["players"],
  },
  {
    key: "games",
    label: "Games",
    aliases: ["games", "regular-season and postseason games"],
  },
  {
    key: "preseason-games",
    label: "Preseason Games",
    aliases: ["preseason games"],
  },
  {
    key: "weekly-stats",
    label: "Weekly Stats",
    aliases: ["weekly stats", "weekly player statistics"],
  },
  {
    key: "play-by-play",
    label: "Play-by-Play",
    aliases: ["play-by-play", "plays"],
  },
];

export type StatusAppearance = {
  label: string;
  Icon: LucideIcon;
  badgeClassName: string;
  iconClassName: string;
  cardClassName: string;
};

export function getStatusAppearance(
  status: SyncStatus | SystemHealth | null | undefined,
): StatusAppearance {
  const normalizedStatus = normalizeStatus(status);

  if (normalizedStatus === "SUCCESS" || normalizedStatus === "HEALTHY") {
    return {
      label: normalizedStatus === "HEALTHY" ? "Healthy" : "Success",
      Icon: CheckCircle2,
      badgeClassName: "border-emerald-200 bg-emerald-50 text-emerald-800",
      iconClassName: "bg-emerald-100 text-emerald-700",
      cardClassName: "border-emerald-200",
    };
  }

  if (normalizedStatus === "RUNNING" || normalizedStatus === "UPDATING") {
    return {
      label: "Updating",
      Icon: RefreshCw,
      badgeClassName: "border-blue-200 bg-blue-50 text-blue-800",
      iconClassName: "bg-blue-100 text-blue-700",
      cardClassName: "border-blue-200",
    };
  }

  if (normalizedStatus === "STALE" || normalizedStatus === "PARTIAL") {
    return {
      label: normalizedStatus === "STALE" ? "Stale" : "Partial",
      Icon: Clock3,
      badgeClassName: "border-amber-200 bg-amber-50 text-amber-800",
      iconClassName: "bg-amber-100 text-amber-700",
      cardClassName: "border-amber-200",
    };
  }

  if (normalizedStatus === "SKIPPED") {
    return {
      label: "Skipped",
      Icon: Clock3,
      badgeClassName: "border-sky-200 bg-sky-50 text-sky-800",
      iconClassName: "bg-sky-100 text-sky-700",
      cardClassName: "border-sky-200",
    };
  }

  if (normalizedStatus === "FAILED") {
    return {
      label: "Failed",
      Icon: AlertTriangle,
      badgeClassName: "border-red-200 bg-red-50 text-red-800",
      iconClassName: "bg-red-100 text-red-700",
      cardClassName: "border-red-200",
    };
  }

  if (normalizedStatus === "NEVER_UPDATED") {
    return {
      label: "Not Run",
      Icon: HelpCircle,
      badgeClassName: "border-neutral-200 bg-neutral-100 text-neutral-700",
      iconClassName: "bg-neutral-100 text-neutral-600",
      cardClassName: "border-neutral-200",
    };
  }

  return {
    label: formatStatusLabel(normalizedStatus),
    Icon: Activity,
    badgeClassName: "border-neutral-200 bg-neutral-100 text-neutral-700",
    iconClassName: "bg-neutral-100 text-neutral-600",
    cardClassName: "border-neutral-200",
  };
}

export function normalizeStatus(
  status: SyncStatus | SystemHealth | null | undefined,
) {
  return (status ?? "UNKNOWN").toString().trim().toUpperCase();
}

export function formatStatusLabel(status: SyncStatus | SystemHealth | null) {
  return normalizeStatus(status)
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function formatDuration(seconds: number | null | undefined) {
  if (seconds === null || seconds === undefined) {
    return "-";
  }

  if (seconds < 1) {
    return `${seconds.toFixed(1)} sec`;
  }

  if (seconds < 60) {
    return `${seconds.toFixed(seconds < 10 ? 1 : 0)} sec`;
  }

  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.round(seconds % 60);

  if (minutes < 60) {
    return remainingSeconds > 0
      ? `${minutes}m ${remainingSeconds}s`
      : `${minutes}m`;
  }

  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;

  return remainingMinutes > 0 ? `${hours}h ${remainingMinutes}m` : `${hours}h`;
}

export function formatNumber(value: number | null | undefined) {
  if (value === null || value === undefined) {
    return "-";
  }

  return value.toLocaleString();
}

export function formatRelativeMinutes(ageMinutes: number | null | undefined) {
  if (ageMinutes === null || ageMinutes === undefined) {
    return "No successful update";
  }

  const minutes = Math.max(0, Math.round(ageMinutes));

  if (minutes < 1) {
    return "moments ago";
  }

  if (minutes < 60) {
    return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  }

  const hours = Math.floor(minutes / 60);

  if (hours < 24) {
    return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  }

  const days = Math.floor(hours / 24);

  return `${days} day${days === 1 ? "" : "s"} ago`;
}

export function formatDateTime(value: string | null | undefined) {
  if (!value) {
    return "-";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "-";
  }

  const datePart = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(date);

  const timePart = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);

  return `${datePart} ${timePart}`;
}

export function getDatasetStatus(
  datasets: DatasetStatusResponse[],
  definition: DatasetDefinition,
) {
  return datasets.find((dataset) => {
    const normalizedName = dataset.dataset.trim().toLowerCase();
    return definition.aliases.some((alias) => alias === normalizedName);
  });
}

export function getApiUrl(path: string) {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/v1";

  return `${baseUrl.replace(/\/$/, "")}${path}`;
}

export function getSkippedStepCount({
  total_steps,
  successful_steps,
  failed_steps,
}: {
  total_steps: number;
  successful_steps: number;
  failed_steps: number;
}) {
  return Math.max(0, total_steps - successful_steps - failed_steps);
}
