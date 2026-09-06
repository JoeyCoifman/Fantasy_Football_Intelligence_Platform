import { CircleHelp, HeartPulse, TriangleAlert } from "lucide-react";
import type { PlayerInjury } from "@/types/api";

export function PlayerInjuryStatus({ injury, detailed = false }: {
  injury?: PlayerInjury | null;
  detailed?: boolean;
}) {
  const status = injury?.availability ?? "unknown";
  const warning = status === "injured" || status === "not_playing";
  const Icon = warning ? TriangleAlert : status === "no_injury_reported" ? HeartPulse : CircleHelp;
  const tone = status === "not_playing" ? "bg-red-50 text-red-800" : warning
    ? "bg-amber-50 text-amber-900" : status === "no_injury_reported"
      ? "bg-emerald-50 text-emerald-800" : "bg-neutral-100 text-neutral-700";

  return (
    <div className="min-w-0 space-y-2 text-sm">
      <span className={`inline-flex max-w-full items-center gap-2 rounded px-2 py-1 font-bold ${tone}`}>
        <Icon size={16} className="shrink-0" aria-hidden="true" />
        <span className="break-words">{injury?.label ?? "Injury status unavailable"}</span>
      </span>
      {injury?.body_part && <p className="font-semibold text-neutral-800">{injury.body_part}</p>}
      {detailed && (
        <>
          <dl className="grid gap-3 text-neutral-800 sm:grid-cols-2">
            <div><dt className="font-semibold">Reported injury</dt><dd className="break-words">{injury?.notes || (status === "no_injury_reported" ? "None reported" : "Details not reported")}</dd></div>
            <div><dt className="font-semibold">Practice</dt><dd>{[injury?.practice, injury?.practice_description].filter(Boolean).join(" - ") || "Not reported"}</dd></div>
            <div><dt className="font-semibold">Reported since</dt><dd>{injury?.reported_since ? `${injury.reported_since} (${injury.days_since_reported} days since reported)` : "Start date not reported"}</dd></div>
            <div><dt className="font-semibold">Expected return</dt><dd>{injury?.return_timetable || "Return timetable not reported"}</dd></div>
          </dl>
          <p className="text-xs text-neutral-500">{injury?.source && injury.checked_at ? `${injury.source} retrieved ${new Date(injury.checked_at).toLocaleString()}. ` : "Current injury information unavailable. "}Current report, not confirmed game-day availability. Report update time is not supplied.</p>
        </>
      )}
    </div>
  );
}
