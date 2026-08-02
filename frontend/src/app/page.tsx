import Link from "next/link";
import type { ComponentType } from "react";
import {
  ArrowLeftRight,
  BarChart3,
  CalendarDays,
  ChevronRight,
  ClipboardList,
  Search,
  Shield,
  SlidersHorizontal,
  TrendingUp,
} from "lucide-react";

const quickLinks = [
  { label: "Search players", href: "/players", icon: Search },
  { label: "Fantasy leaders", href: "/leaders", icon: BarChart3 },
  { label: "Compare players", href: "/compare", icon: ArrowLeftRight },
  { label: "Trade analyzer", href: "/trade-analyzer", icon: Shield },
];

const headlines = [
  "Waiver targets gaining late-round draft value",
  "Volume profiles to trust before Week 1",
  "Rookies with fantasy-relevant opportunity",
];

const workflowCards = [
  {
    label: "Research",
    title: "Find a player",
    detail: "Name, team, and position filters",
    href: "/players",
    icon: Search,
  },
  {
    label: "Rank",
    title: "Open leaders",
    detail: "Fantasy, passing, rushing, receiving",
    href: "/leaders",
    icon: BarChart3,
  },
  {
    label: "Decide",
    title: "Evaluate a trade",
    detail: "Package value and roster need",
    href: "/trade-analyzer",
    icon: Shield,
  },
];

const scoreTiles = [
  { label: "QB", value: "Pass TD weight", detail: "High leverage" },
  { label: "RB", value: "Touch share", detail: "Opportunity first" },
  { label: "WR", value: "Target rate", detail: "Stable signal" },
  { label: "TE", value: "Route share", detail: "Trend watch" },
];

export default function Home() {
  return (
    <section className="mx-auto max-w-7xl">
      <div className="mb-4 border border-neutral-300 bg-white shadow-sm">
        <div className="border-b border-neutral-200 px-4 py-3">
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            NFL Fantasy Intelligence
          </p>
          <h1 className="mt-1 text-3xl font-black tracking-tight text-neutral-950">
            Fantasy IQ
          </h1>
        </div>

        <div className="grid divide-y divide-neutral-200 text-xs font-black uppercase tracking-wide text-neutral-700 sm:grid-cols-4 sm:divide-x sm:divide-y-0">
          {scoreTiles.map((tile) => (
            <div key={tile.label} className="flex items-center gap-3 px-4 py-3">
              <span className="bg-neutral-950 px-2 py-1 text-white">
                {tile.label}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-neutral-950">
                  {tile.value}
                </span>
                <span className="block truncate text-neutral-500">
                  {tile.detail}
                </span>
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[220px_minmax(0,1fr)_260px]">
        <aside className="space-y-4">
          <div className="border border-neutral-200 bg-white shadow-sm">
            <div className="border-b border-neutral-200 px-4 py-3">
              <h2 className="text-sm font-black uppercase text-neutral-950">
                Quick Links
              </h2>
            </div>

            <div className="divide-y divide-neutral-200">
              {quickLinks.map((item) => {
                const Icon = item.icon;

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="flex items-center justify-between gap-3 px-4 py-3 text-sm font-bold text-neutral-900 transition hover:bg-neutral-100"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <Icon size={16} className="shrink-0 text-red-700" />
                      <span className="truncate">{item.label}</span>
                    </span>
                    <ChevronRight size={16} className="shrink-0" />
                  </Link>
                );
              })}
            </div>
          </div>

          <div className="border border-neutral-200 bg-white p-4 shadow-sm">
            <p className="text-xs font-black uppercase tracking-wide text-red-700">
              Team Tools
            </p>
            <h2 className="mt-2 text-lg font-black text-neutral-950">
              Roster flow
            </h2>
            <p className="mt-2 text-sm leading-6 text-neutral-600">
              Keep team, trade, and lineup work close to your player research.
            </p>
            <Link
              href="/my-team"
              className="mt-4 inline-flex items-center gap-2 text-sm font-black uppercase text-red-700"
            >
              Open team
              <ChevronRight size={16} />
            </Link>
          </div>
        </aside>

        <div className="space-y-4">
          <article className="overflow-hidden border border-neutral-200 bg-white shadow-sm">
            <div className="grid min-h-[320px] lg:grid-cols-[1fr_240px]">
              <div className="relative flex flex-col justify-end bg-neutral-950 p-5 text-white sm:p-7">
                <div className="absolute inset-0 opacity-30">
                  <div className="h-full w-full bg-[linear-gradient(135deg,#991b1b_0%,#111827_42%,#000000_100%)]" />
                </div>

                <div className="relative">
                  <p className="text-xs font-black uppercase tracking-wider text-red-300">
                    Draft Command Center
                  </p>
                  <h2 className="mt-2 max-w-2xl text-3xl font-black leading-tight tracking-tight text-white sm:text-5xl">
                    Make every fantasy decision from one working board.
                  </h2>
                  <p className="mt-4 max-w-xl text-sm leading-6 text-neutral-200 sm:text-base">
                    Search players, inspect profiles, compare production, and
                    move into roster decisions without leaving the platform.
                  </p>
                </div>
              </div>

              <div className="divide-y divide-neutral-200 bg-white">
                {[
                  ["Player Search", "Find NFL profiles fast", "/players"],
                  ["Leaders", "Rank fantasy production", "/leaders"],
                  ["Games", "Review matchup context", "/games"],
                ].map(([label, detail, href]) => (
                  <Link
                    key={href}
                    href={href}
                    className="block p-4 transition hover:bg-neutral-100"
                  >
                    <p className="text-xs font-black uppercase text-red-700">
                      {label}
                    </p>
                    <p className="mt-1 text-sm font-bold text-neutral-800">
                      {detail}
                    </p>
                  </Link>
                ))}
              </div>
            </div>
          </article>

          <div className="grid gap-4 md:grid-cols-3">
            {workflowCards.map((card) => {
              const Icon = card.icon;

              return (
                <Link
                  key={card.href}
                  href={card.href}
                  className="border border-neutral-200 bg-white p-4 shadow-sm transition hover:border-red-300 hover:shadow-md"
                >
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-xs font-black uppercase tracking-wide text-red-700">
                        {card.label}
                      </p>
                      <h2 className="mt-1 text-lg font-black text-neutral-950">
                        {card.title}
                      </h2>
                    </div>
                    <div className="bg-neutral-950 p-2 text-white">
                      <Icon size={18} />
                    </div>
                  </div>
                  <p className="mt-3 text-sm font-semibold leading-5 text-neutral-600">
                    {card.detail}
                  </p>
                </Link>
              );
            })}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <ModuleLink
              href="/compare"
              icon={ArrowLeftRight}
              label="Player Comparison"
              title="Side-by-side production reads"
              body="Compare player profiles, season totals, and weekly stability with a layout ready for deeper analytics."
            />

            <ModuleLink
              href="/games"
              icon={CalendarDays}
              label="Game Context"
              title="Matchup-aware decisions"
              body="Keep schedules, opponents, and weekly context connected to player evaluation."
            />
          </div>
        </div>

        <aside className="space-y-4">
          <div className="border border-neutral-200 bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b border-neutral-200 px-4 py-3">
              <ClipboardList size={17} className="text-red-700" />
              <h2 className="text-sm font-black uppercase text-neutral-950">
                Decision Queue
              </h2>
            </div>

            <div className="space-y-3 p-4">
              {[
                ["1", "Search target players"],
                ["2", "Check leader context"],
                ["3", "Compare before moving"],
              ].map(([step, label]) => (
                <div key={step} className="flex items-center gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center bg-neutral-950 text-xs font-black text-white">
                    {step}
                  </span>
                  <span className="text-sm font-bold text-neutral-800">
                    {label}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="border border-neutral-200 bg-white p-4 shadow-sm">
            <div className="flex items-center gap-2">
              <SlidersHorizontal size={18} className="text-red-700" />
              <h2 className="text-sm font-black uppercase text-neutral-950">
                Workspace
              </h2>
            </div>
            <p className="mt-3 text-sm leading-6 text-neutral-600">
              Search, filters, profiles, leaderboards, and weekly logs are built
              as repeatable tools instead of one-off pages.
            </p>
          </div>

          <div className="border border-neutral-200 bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b border-neutral-200 px-3 py-2">
              <TrendingUp size={14} className="text-red-700" />
              <h2 className="text-xs font-black uppercase text-neutral-950">
                Newswire
              </h2>
            </div>

            <div className="divide-y divide-neutral-200">
              {headlines.map((headline) => (
                <div key={headline} className="px-3 py-2">
                  <p className="text-xs font-semibold leading-5 text-neutral-700">
                    {headline}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}

function ModuleLink({
  href,
  icon: Icon,
  label,
  title,
  body,
}: {
  href: string;
  icon: ComponentType<{ size?: number; className?: string }>;
  label: string;
  title: string;
  body: string;
}) {
  return (
    <Link
      href={href}
      className="border border-neutral-200 bg-white p-5 shadow-sm transition hover:border-red-300 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-black uppercase tracking-wide text-red-700">
            {label}
          </p>
          <h2 className="mt-2 text-xl font-black text-neutral-950">{title}</h2>
        </div>
        <div className="bg-neutral-950 p-3 text-white">
          <Icon size={22} />
        </div>
      </div>
      <p className="mt-4 text-sm leading-6 text-neutral-600">{body}</p>
    </Link>
  );
}
