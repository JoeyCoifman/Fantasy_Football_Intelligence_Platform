import { ArrowLeftRight, Shield, TrendingUp } from "lucide-react";

function TradePackage({ label }: { label: string }) {
  return (
    <div className="border border-neutral-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-3">
        <div className="rounded-sm bg-neutral-950 p-2 text-white">
          <Shield size={20} />
        </div>
        <h2 className="text-lg font-black text-neutral-950">{label}</h2>
      </div>

      <div className="mt-5 border border-dashed border-neutral-300 bg-neutral-100 p-8 text-center text-sm font-semibold text-neutral-500">
        Add players to this package
      </div>
    </div>
  );
}

export default function TradeAnalyzerPage() {
  return (
    <section className="mx-auto max-w-6xl">
      <p className="text-xs font-black uppercase tracking-wider text-red-700">
        Trade Desk
      </p>

      <h1 className="mt-2 text-3xl font-black text-neutral-950">
        Trade Analyzer
      </h1>

      <p className="mt-2 max-w-2xl text-neutral-600">
        Compare trade packages and evaluate fantasy value.
      </p>

      <div className="mt-8 grid gap-4 lg:grid-cols-[1fr_auto_1fr]">
        <TradePackage label="You Send" />

        <div className="flex items-center justify-center">
          <div className="rounded-sm bg-red-700 p-3 text-white">
            <ArrowLeftRight size={24} />
          </div>
        </div>

        <TradePackage label="You Receive" />
      </div>

      <div className="mt-4 bg-neutral-950 p-5 text-white shadow-sm">
        <div className="flex items-center gap-3">
          <div className="rounded-sm bg-red-700 p-2 text-white">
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
