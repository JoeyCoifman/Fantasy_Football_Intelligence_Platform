import { History } from "lucide-react";

import {
  formatDateTime,
  formatDuration,
  formatNumber,
  getSkippedStepCount,
} from "../status-utils";
import type { DataSyncRunSummary } from "../types";
import { TableSkeleton } from "./LoadingSkeleton";
import { StatusBadge } from "./StatusBadge";

export function SyncHistoryTable({
  runs,
  isLoading,
  selectedRunId,
  onSelectRun,
}: {
  runs: DataSyncRunSummary[];
  isLoading: boolean;
  selectedRunId: number | null;
  onSelectRun: (runId: number) => void;
}) {
  if (isLoading) {
    return (
      <section>
        <TableSkeleton />
      </section>
    );
  }

  return (
    <section className="surface overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-100 px-5 py-4">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            Recent Sync History
          </p>
          <h2 className="mt-1 flex items-center gap-2 text-2xl font-black tracking-tight text-neutral-950">
            <History size={22} className="text-red-700" />
            Update Runs
          </h2>
        </div>
        <span className="rounded-full bg-neutral-100 px-3 py-1 text-xs font-black uppercase text-neutral-600">
          {formatNumber(runs.length)} shown
        </span>
      </div>

      {runs.length === 0 ? (
        <div className="p-10 text-center font-semibold text-neutral-500">
          No updates have been run yet.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-left">
            <thead>
              <tr className="bg-neutral-900 text-xs font-black uppercase tracking-wider text-white">
                <th className="px-5 py-4">Run ID</th>
                <th className="px-5 py-4">Season</th>
                <th className="px-5 py-4">Status</th>
                <th className="px-5 py-4">Started</th>
                <th className="px-5 py-4">Finished</th>
                <th className="px-5 py-4">Duration</th>
                <th className="px-5 py-4">Successful Steps</th>
                <th className="px-5 py-4">Skipped Steps</th>
                <th className="px-5 py-4">Failed Steps</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const isSelected = run.id === selectedRunId;
                const skippedSteps = getSkippedStepCount(run);

                return (
                  <tr
                    key={run.id}
                    tabIndex={0}
                    onClick={() => onSelectRun(run.id)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        onSelectRun(run.id);
                      }
                    }}
                    className={[
                      "cursor-pointer border-b border-neutral-100 text-sm transition focus:outline-none focus:ring-2 focus:ring-inset focus:ring-red-200",
                      isSelected
                        ? "bg-red-50"
                        : "bg-white hover:bg-neutral-50",
                    ].join(" ")}
                  >
                    <td className="px-5 py-4 font-black text-neutral-950">
                      #{run.id}
                    </td>
                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {run.season}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge status={run.status} compact />
                    </td>
                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {formatDateTime(run.started_at)}
                    </td>
                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {formatDateTime(run.finished_at)}
                    </td>
                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {formatDuration(run.duration_seconds)}
                    </td>
                    <td className="px-5 py-4 font-black text-emerald-700">
                      {run.successful_steps}
                    </td>
                    <td className="px-5 py-4 font-black text-sky-700">
                      {skippedSteps}
                    </td>
                    <td className="px-5 py-4 font-black text-red-700">
                      {run.failed_steps}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
