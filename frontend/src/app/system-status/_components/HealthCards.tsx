import { Activity, CalendarDays, Database, Hash } from "lucide-react";
import type { ComponentType, ReactNode } from "react";

import {
  formatDateTime,
  formatRelativeMinutes,
  getStatusAppearance,
} from "../status-utils";
import type { SystemStatusResponse } from "../types";
import { CardSkeleton } from "./LoadingSkeleton";
import { StatusBadge } from "./StatusBadge";

export function HealthCards({
  status,
  isLoading,
}: {
  status: SystemStatusResponse | null;
  isLoading: boolean;
}) {
  if (isLoading) {
    return (
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, index) => (
          <CardSkeleton key={index} />
        ))}
      </section>
    );
  }

  if (!status) {
    return null;
  }

  const healthAppearance = getStatusAppearance(status.status);

  return (
    <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      <MetricCard
        label="Platform Health"
        value={healthAppearance.label}
        detail={<StatusBadge status={status.status} />}
        Icon={Activity}
        iconClassName={healthAppearance.iconClassName}
      />

      <MetricCard
        label="Current Season"
        value={status.current_season.toString()}
        detail="Active NFL data season"
        Icon={CalendarDays}
        iconClassName="bg-neutral-100 text-neutral-700"
      />

      <MetricCard
        label="Last Successful Update"
        value={formatRelativeMinutes(status.age_minutes)}
        detail={formatDateTime(status.last_successful_update_at)}
        Icon={Database}
        iconClassName="bg-red-100 text-red-700"
      />

      <MetricCard
        label="Latest Run"
        value={status.latest_run_id ? `#${status.latest_run_id}` : "-"}
        detail={
          status.latest_run_status ? (
            <StatusBadge status={status.latest_run_status} compact />
          ) : (
            "No run recorded"
          )
        }
        Icon={Hash}
        iconClassName="bg-neutral-100 text-neutral-700"
      />
    </section>
  );
}

function MetricCard({
  label,
  value,
  detail,
  Icon,
  iconClassName,
}: {
  label: string;
  value: string;
  detail: string | ReactNode;
  Icon: ComponentType<{ size?: number; className?: string }>;
  iconClassName: string;
}) {
  return (
    <article className="surface p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
            {label}
          </p>
          <p className="mt-3 truncate text-2xl font-black tracking-tight text-neutral-950">
            {value}
          </p>
          <div className="mt-3 text-sm font-semibold text-neutral-500">
            {detail}
          </div>
        </div>

        <div
          className={[
            "flex h-11 w-11 shrink-0 items-center justify-center rounded-lg",
            iconClassName,
          ].join(" ")}
        >
          <Icon size={22} />
        </div>
      </div>
    </article>
  );
}
