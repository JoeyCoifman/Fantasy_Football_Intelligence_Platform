import type { ReactNode } from "react";
import { LoaderCircle } from "lucide-react";

export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="border-b-4 border-neutral-950 bg-white px-5 py-4 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            {eyebrow}
          </p>

          <h1 className="mt-1 text-3xl font-black tracking-tight text-neutral-950">
            {title}
          </h1>

          {description && (
            <p className="mt-1 max-w-3xl text-sm text-neutral-600">
              {description}
            </p>
          )}
        </div>

        {action && <div className="shrink-0">{action}</div>}
      </div>
    </div>
  );
}

export function SectionHeader({
  eyebrow,
  title,
  aside,
}: {
  eyebrow: string;
  title: string;
  aside?: ReactNode;
}) {
  return (
    <div className="border-b border-neutral-200 px-5 py-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            {eyebrow}
          </p>

          <h2 className="mt-1 text-2xl font-black text-neutral-950">
            {title}
          </h2>
        </div>

        {aside}
      </div>
    </div>
  );
}

export function LoadingState({ label }: { label: string }) {
  return (
    <div className="flex min-h-64 items-center justify-center border border-neutral-200 bg-white">
      <div className="flex items-center gap-3 font-semibold text-neutral-600">
        <LoaderCircle className="animate-spin" size={24} />
        {label}
      </div>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="border border-red-200 bg-red-50 p-5 font-semibold text-red-700">
      {message}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="border border-dashed border-neutral-300 bg-white p-10 text-center font-semibold text-neutral-500">
      {message}
    </div>
  );
}

export function StatCard({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: string;
  tone?: "default" | "dark" | "red";
}) {
  const toneClassName =
    tone === "dark"
      ? "border-neutral-950 bg-neutral-950 text-white"
      : tone === "red"
        ? "border-red-700 bg-red-700 text-white"
        : "border-neutral-200 bg-neutral-100 text-neutral-950";

  return (
    <div className={["border p-4", toneClassName].join(" ")}>
      <p
        className={[
          "text-xs font-black uppercase tracking-wider",
          tone === "default" ? "text-neutral-500" : "text-white/70",
        ].join(" ")}
      >
        {label}
      </p>

      <p className="mt-2 text-2xl font-black">{value}</p>
    </div>
  );
}

export function FieldCard({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="bg-neutral-100 p-4">
      <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
        {label}
      </p>

      <p className="mt-2 font-black text-neutral-950">{value}</p>
    </div>
  );
}

export function StatusBadge({
  children,
  tone = "dark",
}: {
  children: ReactNode;
  tone?: "dark" | "red" | "light";
}) {
  const toneClassName =
    tone === "red"
      ? "bg-red-700 text-white"
      : tone === "light"
        ? "bg-white text-neutral-950"
        : "bg-neutral-950 text-white";

  return (
    <span
      className={[
        "inline-flex items-center px-3 py-1 text-xs font-black uppercase tracking-wide",
        toneClassName,
      ].join(" ")}
    >
      {children}
    </span>
  );
}
