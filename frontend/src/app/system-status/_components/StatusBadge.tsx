import { getStatusAppearance } from "../status-utils";
import type { SyncStatus, SystemHealth } from "../types";

export function StatusBadge({
  status,
  compact = false,
}: {
  status: SyncStatus | SystemHealth | null | undefined;
  compact?: boolean;
}) {
  const appearance = getStatusAppearance(status);

  return (
    <span
      className={[
        "inline-flex items-center gap-1.5 rounded-full border font-black uppercase tracking-wide",
        compact ? "px-2 py-1 text-[10px]" : "px-3 py-1.5 text-xs",
        appearance.badgeClassName,
      ].join(" ")}
    >
      <appearance.Icon
        size={compact ? 12 : 14}
        className={
          status === "RUNNING" || status === "UPDATING"
            ? "animate-spin"
            : ""
        }
      />
      {appearance.label}
    </span>
  );
}
