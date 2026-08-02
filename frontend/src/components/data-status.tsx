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

type SystemStatus =
  | "HEALTHY"
  | "UPDATING"
  | "FAILED"
  | "STALE"
  | "NEVER_UPDATED";

type SystemStatusResponse = {
  status: SystemStatus;
  current_season: number;

  latest_run_id: number | null;
  latest_run_status: string | null;
  latest_run_started_at: string | null;
  latest_run_finished_at: string | null;

  last_successful_update_at: string | null;
  age_minutes: number | null;
  stale_after_minutes: number;

  datasets: {
    dataset: string;
    status: string;
    last_started_at: string | null;
    last_finished_at: string | null;
    duration_seconds: number | null;
    records_processed: number | null;
    error_message: string | null;
  }[];
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;

const REFRESH_INTERVAL_MS = 60_000;

export default function DataStatus() {
  const [statusData, setStatusData] =
    useState<SystemStatusResponse | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [requestFailed, setRequestFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function loadStatus(showLoading: boolean) {
      if (!API_BASE_URL) {
        setRequestFailed(true);
        setIsLoading(false);
        return;
      }

      if (showLoading) {
        setIsLoading(true);
      }

      try {
        const response = await fetch(
          `${API_BASE_URL}/system/status`,
          {
            signal: controller.signal,
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error(
            `System status request failed with status ${response.status}.`,
          );
        }

        const data: SystemStatusResponse =
          await response.json();

        setStatusData(data);
        setRequestFailed(false);
      } catch (error) {
        if (
          error instanceof DOMException &&
          error.name === "AbortError"
        ) {
          return;
        }

        console.error(error);
        setRequestFailed(true);
      } finally {
        if (showLoading) {
          setIsLoading(false);
        }
      }
    }

    loadStatus(true);

    const refreshTimer = window.setInterval(() => {
      loadStatus(false);
    }, REFRESH_INTERVAL_MS);

    return () => {
      controller.abort();
      window.clearInterval(refreshTimer);
    };
  }, []);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-500">
        <LoaderCircle
          size={15}
          className="animate-spin"
        />
        Checking data status
      </div>
    );
  }

  if (requestFailed || !statusData) {
    return (
      <Link
        href="/system-status"
        className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 transition hover:bg-red-100"
      >
        <AlertTriangle size={15} />
        Status unavailable
      </Link>
    );
  }

  const appearance = getStatusAppearance(
    statusData.status,
  );

  return (
    <Link
      href="/system-status"
      className={[
        "block rounded-lg border px-3 py-2 transition",
        appearance.containerClassName,
      ].join(" ")}
      aria-label="Open platform data status"
    >
      <div className="flex items-center gap-2">
        <appearance.Icon
          size={15}
          className={
            statusData.status === "UPDATING"
              ? "animate-spin"
              : ""
          }
        />

        <span className="text-xs font-black uppercase tracking-wide">
          {appearance.label}
        </span>
      </div>

      <p className="mt-1 text-xs font-semibold opacity-80">
        {formatLastUpdated(statusData)}
      </p>
    </Link>
  );
}

function getStatusAppearance(status: SystemStatus) {
  if (status === "HEALTHY") {
    return {
      label: "Data Healthy",
      Icon: CheckCircle2,
      containerClassName:
        "border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100",
    };
  }

  if (status === "UPDATING") {
    return {
      label: "Updating Data",
      Icon: RefreshCw,
      containerClassName:
        "border-blue-200 bg-blue-50 text-blue-800 hover:bg-blue-100",
    };
  }

  if (status === "STALE") {
    return {
      label: "Data Stale",
      Icon: Clock3,
      containerClassName:
        "border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100",
    };
  }

  if (status === "FAILED") {
    return {
      label: "Update Failed",
      Icon: AlertTriangle,
      containerClassName:
        "border-red-200 bg-red-50 text-red-800 hover:bg-red-100",
    };
  }

  return {
    label: "Never Updated",
    Icon: Clock3,
    containerClassName:
      "border-slate-200 bg-slate-100 text-slate-700 hover:bg-slate-200",
  };
}

function formatLastUpdated(
  statusData: SystemStatusResponse,
) {
  if (statusData.status === "UPDATING") {
    return "An update is currently running";
  }

  if (
    statusData.last_successful_update_at === null ||
    statusData.age_minutes === null
  ) {
    return "No successful update recorded";
  }

  const minutes = Math.max(
    0,
    Math.round(statusData.age_minutes),
  );

  if (minutes < 1) {
    return "Updated moments ago";
  }

  if (minutes < 60) {
    return `Updated ${minutes} minute${
      minutes === 1 ? "" : "s"
    } ago`;
  }

  const hours = Math.floor(minutes / 60);

  if (hours < 24) {
    return `Updated ${hours} hour${
      hours === 1 ? "" : "s"
    } ago`;
  }

  const days = Math.floor(hours / 24);

  return `Updated ${days} day${
    days === 1 ? "" : "s"
  } ago`;
}