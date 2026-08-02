export function LoadingSkeleton({
  className = "",
}: {
  className?: string;
}) {
  return (
    <div
      className={[
        "animate-pulse rounded-lg bg-neutral-200/80",
        className,
      ].join(" ")}
    />
  );
}

export function CardSkeleton() {
  return (
    <div className="surface p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <LoadingSkeleton className="h-3 w-24" />
          <LoadingSkeleton className="mt-4 h-8 w-32" />
          <LoadingSkeleton className="mt-3 h-3 w-40" />
        </div>
        <LoadingSkeleton className="h-10 w-10 rounded-full" />
      </div>
    </div>
  );
}

export function TableSkeleton() {
  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-4">
        <LoadingSkeleton className="h-6 w-48" />
      </div>
      <div className="space-y-1 p-4">
        {Array.from({ length: 6 }, (_, index) => (
          <LoadingSkeleton key={index} className="h-12 w-full" />
        ))}
      </div>
    </div>
  );
}
