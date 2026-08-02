import { X } from "lucide-react";
import type { ReactNode } from "react";

import {
  DATASET_DEFINITIONS,
  formatDateTime,
  formatDuration,
  formatNumber,
  normalizeStatus,
} from "../status-utils";
import type { DataSyncRunDetail, DataSyncStep } from "../types";
import { LoadingSkeleton } from "./LoadingSkeleton";
import { StatusBadge } from "./StatusBadge";

export function RunDetailsDrawer({
  runId,
  run,
  isLoading,
  error,
  onClose,
  onRetry,
}: {
  runId: number | null;
  run: DataSyncRunDetail | null;
  isLoading: boolean;
  error: boolean;
  onClose: () => void;
  onRetry: () => void;
}) {
  if (!runId) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-[70]">
      <button
        type="button"
        aria-label="Close run details"
        onClick={onClose}
        className="absolute inset-0 h-full w-full bg-neutral-950/35"
      />

      <aside className="absolute right-0 top-0 flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-neutral-100 px-5 py-5">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Run Details
            </p>
            <h2 className="mt-1 text-3xl font-black tracking-tight text-neutral-950">
              Run #{runId}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-lg p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-950"
          >
            <X size={22} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {isLoading && <DrawerSkeleton />}

          {!isLoading && error && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-red-800">
              <p className="font-black">Unable to load platform status.</p>
              <button
                type="button"
                onClick={onRetry}
                className="mt-4 rounded-lg bg-red-700 px-4 py-2 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
              >
                Retry
              </button>
            </div>
          )}

          {!isLoading && !error && run && (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <RunMetric label="Status" value={<StatusBadge status={run.status} />} />
                <RunMetric label="Duration" value={formatDuration(run.duration_seconds)} />
                <RunMetric label="Started" value={formatDateTime(run.started_at)} />
                <RunMetric label="Finished" value={formatDateTime(run.finished_at)} />
              </div>

              {run.error_message && (
                <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm font-semibold text-red-700">
                  <p className="font-black uppercase tracking-wide">
                    Error Message
                  </p>
                  <p className="mt-2">{run.error_message}</p>
                </div>
              )}

              <div className="mt-6">
                <h3 className="text-lg font-black text-neutral-950">
                  Steps
                </h3>
                <div className="mt-3 space-y-3">
                  {getOrderedSteps(run.steps).map((step) => (
                    <StepRow key={step.id} step={step} />
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}

function RunMetric({
  label,
  value,
}: {
  label: string;
  value: string | ReactNode;
}) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
      <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
        {label}
      </p>
      <div className="mt-2 font-black text-neutral-950">{value}</div>
    </div>
  );
}

function StepRow({ step }: { step: DataSyncStep }) {
  const normalizedStatus = normalizeStatus(step.status);
  const hasFailure = normalizedStatus === "FAILED";
  const hasSkippedMessage =
    normalizedStatus === "SKIPPED" && Boolean(step.error_message);

  return (
    <article className="rounded-lg border border-neutral-200 bg-white p-4 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-black text-neutral-950">
            {formatStepName(step.step_name)}
          </p>
          <p className="mt-1 text-sm font-semibold text-neutral-500">
            {formatDuration(step.duration_seconds)} /{" "}
            {formatNumber(step.records_processed)} records
          </p>
        </div>

        <StatusBadge status={step.status} />
      </div>

      {hasSkippedMessage && (
        <div className="mt-4 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm font-semibold text-sky-800">
          <p className="font-black uppercase tracking-wide">
            Waiting on Source
          </p>
          <p className="mt-2">{step.error_message}</p>
        </div>
      )}

      {hasFailure && step.error_message && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm font-semibold text-red-700">
          <p className="font-black uppercase tracking-wide">Error Message</p>
          <p className="mt-2">{step.error_message}</p>
        </div>
      )}
    </article>
  );
}

function DrawerSkeleton() {
  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-2">
        {Array.from({ length: 4 }, (_, index) => (
          <LoadingSkeleton key={index} className="h-24 w-full" />
        ))}
      </div>
      <LoadingSkeleton className="mt-7 h-6 w-24" />
      <div className="mt-3 space-y-3">
        {Array.from({ length: 5 }, (_, index) => (
          <LoadingSkeleton key={index} className="h-24 w-full" />
        ))}
      </div>
    </div>
  );
}

function getOrderedSteps(steps: DataSyncStep[]) {
  const orderMap = new Map(
    DATASET_DEFINITIONS.map((definition, index) => [
      definition.label.toLowerCase(),
      index,
    ]),
  );

  return [...steps].sort((firstStep, secondStep) => {
    const firstOrder =
      orderMap.get(formatStepName(firstStep.step_name).toLowerCase()) ?? 99;
    const secondOrder =
      orderMap.get(formatStepName(secondStep.step_name).toLowerCase()) ?? 99;

    return firstOrder - secondOrder;
  });
}

function formatStepName(stepName: string) {
  const normalizedName = stepName.trim().toLowerCase();
  const matchingDefinition = DATASET_DEFINITIONS.find((definition) =>
    definition.aliases.includes(normalizedName),
  );

  return matchingDefinition?.label ?? stepName;
}
