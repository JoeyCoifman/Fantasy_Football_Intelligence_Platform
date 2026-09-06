type ByeWeekBadgeProps = {
  byeWeek?: number | null;
  selectedWeek?: number | null;
  showUnavailable?: boolean;
};

export function ByeWeekBadge({
  byeWeek,
  selectedWeek,
  showUnavailable = false,
}: ByeWeekBadgeProps) {
  if (!byeWeek) {
    if (!showUnavailable) {
      return null;
    }

    return (
      <span className="inline-flex rounded-lg bg-neutral-100 px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
        Bye --
      </span>
    );
  }

  const isSelectedBye =
    selectedWeek !== null &&
    selectedWeek !== undefined &&
    byeWeek === selectedWeek;

  return (
    <span
      className={[
        "inline-flex rounded-lg px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide",
        isSelectedBye
          ? "bg-amber-100 text-amber-800"
          : "bg-neutral-100 text-neutral-600",
      ].join(" ")}
    >
      {isSelectedBye ? "BYE" : `Bye ${byeWeek}`}
    </span>
  );
}
