"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  getApiUrl,
  HISTORY_REFRESH_INTERVAL_MS,
  STATUS_REFRESH_INTERVAL_MS,
} from "../status-utils";
import type {
  DataSyncRunDetail,
  SyncHistoryResponse,
  SystemStatusResponse,
} from "../types";
import { DatasetStatusGrid } from "./DatasetStatusGrid";
import { ErrorState } from "./ErrorState";
import { HealthCards } from "./HealthCards";
import { RunDetailsDrawer } from "./RunDetailsDrawer";
import { SyncHistoryTable } from "./SyncHistoryTable";
import { SystemStatusHeader } from "./SystemStatusHeader";

export function SystemStatusDashboard() {
  const [statusData, setStatusData] =
    useState<SystemStatusResponse | null>(null);
  const [historyData, setHistoryData] =
    useState<SyncHistoryResponse | null>(null);

  const [isStatusLoading, setIsStatusLoading] = useState(true);
  const [isHistoryLoading, setIsHistoryLoading] = useState(true);
  const [statusFailed, setStatusFailed] = useState(false);
  const [historyFailed, setHistoryFailed] = useState(false);

  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [selectedRun, setSelectedRun] =
    useState<DataSyncRunDetail | null>(null);
  const [isRunLoading, setIsRunLoading] = useState(false);
  const [runFailed, setRunFailed] = useState(false);

  const latestRunRequestId = useRef(0);

  const loadStatus = useCallback(async (showLoading: boolean) => {
    if (showLoading) {
      setIsStatusLoading(true);
    }

    try {
      const data = await fetchJson<SystemStatusResponse>(
        getApiUrl("/system/status"),
      );
      setStatusData(data);
      setStatusFailed(false);
    } catch (error) {
      console.error(error);
      setStatusFailed(true);
    } finally {
      if (showLoading) {
        setIsStatusLoading(false);
      }
    }
  }, []);

  const loadHistory = useCallback(async (showLoading: boolean) => {
    if (showLoading) {
      setIsHistoryLoading(true);
    }

    try {
      const data = await fetchJson<SyncHistoryResponse>(
        getApiUrl("/system/history?page=1&page_size=20"),
      );
      setHistoryData(data);
      setHistoryFailed(false);
    } catch (error) {
      console.error(error);
      setHistoryFailed(true);
    } finally {
      if (showLoading) {
        setIsHistoryLoading(false);
      }
    }
  }, []);

  const loadRunDetails = useCallback(async (runId: number) => {
    const requestId = latestRunRequestId.current + 1;
    latestRunRequestId.current = requestId;

    setSelectedRunId(runId);
    setSelectedRun(null);
    setRunFailed(false);
    setIsRunLoading(true);

    try {
      const data = await fetchJson<DataSyncRunDetail>(
        getApiUrl(`/system/runs/${runId}`),
      );

      if (latestRunRequestId.current === requestId) {
        setSelectedRun(data);
      }
    } catch (error) {
      console.error(error);

      if (latestRunRequestId.current === requestId) {
        setRunFailed(true);
      }
    } finally {
      if (latestRunRequestId.current === requestId) {
        setIsRunLoading(false);
      }
    }
  }, []);

  const retryAll = useCallback(() => {
    loadStatus(true);
    loadHistory(true);
  }, [loadHistory, loadStatus]);

  useEffect(() => {
    const initialLoadTimer = window.setTimeout(() => {
      loadStatus(true);
      loadHistory(true);
    }, 0);

    const statusTimer = window.setInterval(() => {
      loadStatus(false);
    }, STATUS_REFRESH_INTERVAL_MS);

    const historyTimer = window.setInterval(() => {
      loadHistory(false);
    }, HISTORY_REFRESH_INTERVAL_MS);

    return () => {
      window.clearTimeout(initialLoadTimer);
      window.clearInterval(statusTimer);
      window.clearInterval(historyTimer);
    };
  }, [loadHistory, loadStatus]);

  const showGlobalError =
    (statusFailed && !statusData) || (historyFailed && !historyData);

  return (
    <section className="mx-auto max-w-7xl">
      <SystemStatusHeader />

      <div className="mt-6 space-y-8">
        {showGlobalError && <ErrorState onRetry={retryAll} />}

        <HealthCards
          status={statusData}
          isLoading={isStatusLoading && !statusData}
        />

        <DatasetStatusGrid
          datasets={statusData?.datasets ?? []}
          isLoading={isStatusLoading && !statusData}
        />

        {historyFailed && historyData && (
          <ErrorState onRetry={() => loadHistory(true)} />
        )}

        <SyncHistoryTable
          runs={historyData?.runs ?? []}
          isLoading={isHistoryLoading && !historyData}
          selectedRunId={selectedRunId}
          onSelectRun={loadRunDetails}
        />
      </div>

      <RunDetailsDrawer
        runId={selectedRunId}
        run={selectedRun}
        isLoading={isRunLoading}
        error={runFailed}
        onClose={() => {
          latestRunRequestId.current += 1;
          setSelectedRunId(null);
          setSelectedRun(null);
          setRunFailed(false);
          setIsRunLoading(false);
        }}
        onRetry={() => {
          if (selectedRunId) {
            loadRunDetails(selectedRunId);
          }
        }}
      />
    </section>
  );
}

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}.`);
  }

  return response.json() as Promise<T>;
}
