import { ArrowLeftRight, Shield, TrendingUp } from "lucide-react";
import { PageHeader } from "@/components/platform-ui";

function TradePackage({ label }: { label: string }) {
  return (
    <div className="surface p-5">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-neutral-900 p-2 text-white">
          <Shield size={20} />
        </div>
        <h2 className="text-lg font-black text-neutral-950">{label}</h2>
      </div>

      <div className="mt-5 rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-8 text-center text-sm font-semibold text-neutral-500">
        Add players to this package
      </div>
    </div>
  );
}

export default function TradeAnalyzerPage() {
  return (
    <section className="mx-auto max-w-6xl">
      <PageHeader
        eyebrow="Trade Desk"
        title="Trade Analyzer"
        description="Compare trade packages and evaluate fantasy value."
      />

      <div className="mt-6 grid gap-5 lg:grid-cols-[1fr_auto_1fr]">
        <TradePackage label="You Send" />

        <div className="flex items-center justify-center">
          <div className="rounded-lg bg-red-700 p-3 text-white shadow-sm shadow-red-900/20">
            <ArrowLeftRight size={24} />
          </div>
        </div>

        <TradePackage label="You Receive" />
      </div>

      <div className="mt-5 rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-red-700 p-2 text-white">
            <TrendingUp size={20} />
          </div>
          <h2 className="text-lg font-black text-white">Trade Verdict</h2>
        </div>

        <p className="mt-4 text-sm leading-6 text-neutral-300">
          Package value, positional need, weekly volatility, and rest-of-season
          context will render here once trade calculations are connected.
        </p>
      </div>
    </section>
  );
}
