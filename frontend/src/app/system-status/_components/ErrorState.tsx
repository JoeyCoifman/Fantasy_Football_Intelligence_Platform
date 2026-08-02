import { AlertTriangle, RotateCcw } from "lucide-react";

export function ErrorState({
  onRetry,
}: {
  onRetry: () => void;
}) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-red-800 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <AlertTriangle size={22} className="mt-0.5 shrink-0" />
          <div>
            <h2 className="font-black">Unable to load platform status.</h2>
            <p className="mt-1 text-sm font-semibold text-red-700">
              Check the API connection and try again.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-2 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
        >
          <RotateCcw size={16} />
          Retry
        </button>
      </div>
    </div>
  );
}
