"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";

type SystemHealth =
  | "HEALTHY"
  | "UPDATING"
  | "FAILED"
  | "STALE"
  | "NEVER_UPDATED";

type SystemStatusResponse = {
  status: SystemHealth;
  current_season: number;
  latest_run_id: number | null;
  latest_run_status: string | null;
  latest_run_started_at: string | null;
  latest_run_finished_at: string | null;
  last_successful_update_at: string | null;
  age_minutes: number | null;
  stale_after_minutes: number;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const REFRESH_INTERVAL_MS = 60_000;

export default function DataStatusBadge() {
  const [status, setStatus] =
    useState<SystemStatusResponse | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [requestFailed, setRequestFailed] = useState(false);

  useEffect(() => {
    let isMounted = true;

    async function loadStatus() {
      if (!API_BASE_URL) {
        if (isMounted) {
          setRequestFailed(true);
          setIsLoading(false);
        }

        return;
      }

      try {
        const response = await fetch(
          `${API_BASE_URL}/system/status`,
          {
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error(
            `Status request failed with ${response.status}.`,
          );
        }

        const data: SystemStatusResponse =
          await response.json();

        if (isMounted) {
          setStatus(data);
          setRequestFailed(false);
        }
      } catch (error) {
        console.error(error);

        if (isMounted) {
          setRequestFailed(true);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadStatus();

    const timer = window.setInterval(
      loadStatus,
      REFRESH_INTERVAL_MS,
    );

    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, []);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.06] px-3 py-2 text-xs font-black uppercase tracking-wide text-slate-300">
        <LoaderCircle size={14} className="animate-spin" />
        Checking data
      </div>
    );
  }

  if (requestFailed || !status) {
    return (
      <Link
        href="/system-status"
        className="flex items-center gap-2 rounded-lg border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs font-black uppercase tracking-wide text-red-200 transition hover:bg-red-500/15"
        title="The backend data status could not be loaded."
      >
        <AlertTriangle size={14} />
        Status unavailable
      </Link>
    );
  }

  const appearance = getAppearance(status.status);

  return (
    <Link
      href="/system-status"
      className={[
        "flex max-w-[210px] items-center gap-2 rounded-lg border border-white/10 bg-white/[0.06] px-3 py-2",
        "text-xs font-black uppercase tracking-wide transition",
        "hover:bg-white/10",
        appearance.textClassName,
      ].join(" ")}
      title={buildStatusTitle(status)}
      aria-label="Open platform data status"
    >
      <appearance.Icon
        size={14}
        className={
          status.status === "UPDATING"
            ? "animate-spin"
            : ""
        }
      />

      <div className="min-w-0 leading-tight">
        <p className="truncate">{appearance.label}</p>

        <p className="mt-0.5 truncate text-[10px] font-semibold normal-case tracking-normal text-slate-400">
          {formatUpdatedTime(status)}
        </p>
      </div>
    </Link>
  );
}

function getAppearance(status: SystemHealth) {
  if (status === "HEALTHY") {
    return {
      label: "Data Healthy",
      Icon: CheckCircle2,
      textClassName: "text-emerald-300",
    };
  }

  if (status === "UPDATING") {
    return {
      label: "Updating",
      Icon: RefreshCw,
      textClassName: "text-cyan-300",
    };
  }

  if (status === "STALE") {
    return {
      label: "Data Stale",
      Icon: Clock3,
      textClassName: "text-amber-300",
    };
  }

  if (status === "FAILED") {
    return {
      label: "Update Failed",
      Icon: AlertTriangle,
      textClassName: "text-red-300",
    };
  }

  return {
    label: "No Updates",
    Icon: Clock3,
    textClassName: "text-slate-300",
  };
}

function formatUpdatedTime(
  status: SystemStatusResponse,
) {
  if (status.status === "UPDATING") {
    return "Update in progress";
  }

  if (status.age_minutes === null) {
    return `Season ${status.current_season}`;
  }

  const minutes = Math.max(
    0,
    Math.round(status.age_minutes),
  );

  if (minutes < 1) {
    return "Updated moments ago";
  }

  if (minutes < 60) {
    return `${minutes}m ago`;
  }

  const hours = Math.floor(minutes / 60);

  if (hours < 24) {
    return `${hours}h ago`;
  }

  const days = Math.floor(hours / 24);

  return `${days}d ago`;
}

function buildStatusTitle(
  status: SystemStatusResponse,
) {
  const lines = [
    `Status: ${status.status}`,
    `Season: ${status.current_season}`,
    formatUpdatedTime(status),
  ];

  if (status.latest_run_id !== null) {
    lines.push(`Latest run: #${status.latest_run_id}`);
  }

  return lines.join("\n");
}
