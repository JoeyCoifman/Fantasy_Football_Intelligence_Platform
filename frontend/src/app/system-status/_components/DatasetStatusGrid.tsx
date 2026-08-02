import { Database } from "lucide-react";

import {
  DATASET_DEFINITIONS,
  formatDateTime,
  formatDuration,
  formatNumber,
  getDatasetStatus,
  getStatusAppearance,
  normalizeStatus,
} from "../status-utils";
import type { DatasetStatusResponse } from "../types";
import { CardSkeleton } from "./LoadingSkeleton";
import { StatusBadge } from "./StatusBadge";

export function DatasetStatusGrid({
  datasets,
  isLoading,
}: {
  datasets: DatasetStatusResponse[];
  isLoading: boolean;
}) {
  return (
    <section>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            Dataset Status
          </p>
          <h2 className="mt-1 text-2xl font-black tracking-tight text-neutral-950">
            Sync Coverage
          </h2>
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }, (_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {DATASET_DEFINITIONS.map((definition) => {
            const dataset = getDatasetStatus(datasets, definition);
            return (
              <DatasetCard
                key={definition.key}
                label={definition.label}
                dataset={dataset}
              />
            );
          })}
        </div>
      )}
    </section>
  );
}

function DatasetCard({
  label,
  dataset,
}: {
  label: string;
  dataset: DatasetStatusResponse | undefined;
}) {
  const appearance = getStatusAppearance(dataset?.status ?? "NEVER_UPDATED");
  const normalizedStatus = normalizeStatus(dataset?.status);
  const hasFailure = normalizedStatus === "FAILED";
  const hasSkippedMessage =
    normalizedStatus === "SKIPPED" && Boolean(dataset?.error_message);

  return (
    <article
      className={[
        "rounded-lg border bg-white p-5 shadow-sm",
        appearance.cardClassName,
      ].join(" ")}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-lg font-black text-neutral-950">{label}</p>
          <p className="mt-3 text-xs font-black uppercase tracking-wider text-neutral-500">
            Status
          </p>
          <div className="mt-1.5">
            <StatusBadge status={dataset?.status ?? "NEVER_UPDATED"} />
          </div>
        </div>

        <div
          className={[
            "flex h-11 w-11 items-center justify-center rounded-lg",
            appearance.iconClassName,
          ].join(" ")}
        >
          <Database size={21} />
        </div>
      </div>

      <dl className="mt-5 grid grid-cols-2 gap-3">
        <DatasetMetric
          label="Duration"
          value={formatDuration(dataset?.duration_seconds)}
        />
        <DatasetMetric
          label="Records Processed"
          value={formatNumber(dataset?.records_processed)}
        />
        <DatasetMetric
          label="Last Finished"
          value={formatDateTime(dataset?.last_finished_at)}
          wide
        />
      </dl>

      {hasSkippedMessage && (
        <div className="mt-4 rounded-lg border border-sky-200 bg-sky-50 p-3 text-sm font-semibold text-sky-800">
          <p className="font-black uppercase tracking-wide">
            Waiting on Source
          </p>
          <p className="mt-1">{dataset?.error_message}</p>
        </div>
      )}

      {hasFailure && dataset?.error_message && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm font-semibold text-red-700">
          <p className="font-black uppercase tracking-wide">Error Message</p>
          <p className="mt-1">{dataset.error_message}</p>
        </div>
      )}
    </article>
  );
}

function DatasetMetric({
  label,
  value,
  wide = false,
}: {
  label: string;
  value: string;
  wide?: boolean;
}) {
  return (
    <div className={wide ? "col-span-2" : ""}>
      <dt className="text-xs font-black uppercase tracking-wider text-neutral-500">
        {label}
      </dt>
      <dd className="mt-1 truncate font-black text-neutral-950">{value}</dd>
    </div>
  );
}
