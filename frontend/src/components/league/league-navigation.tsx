"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  ClipboardList,
  ArrowLeftRight,
  Home,
  Search,
  Settings,
  Shield,
  Trophy,
  Users,
} from "lucide-react";

import { StatusBadge } from "@/components/platform-ui";
import {
  formatDraftType,
  formatLeagueStatus,
  formatScoringFormat,
} from "@/lib/league-format";
import type { FantasyLeague } from "@/types/fantasy-team";

const LEAGUE_NAV_ITEMS = [
  { label: "Home", segment: "", icon: Home },
  { label: "Teams", segment: "team", icon: Users },
  { label: "Matchup", segment: "matchup", icon: Shield },
  { label: "Players", segment: "players", icon: Search },
  { label: "Standings", segment: "standings", icon: Trophy },
  { label: "Draft", segment: "draft", icon: ClipboardList },
  { label: "Trades & Waivers", segment: "transactions", icon: ArrowLeftRight },
  { label: "Settings", segment: "settings", icon: Settings },
];

export function LeaguePageShell({
  league,
  children,
}: {
  league: FantasyLeague;
  children: React.ReactNode;
}) {
  return (
    <section className="mx-auto max-w-7xl">
      <div className="surface overflow-hidden">
        <div className="border-b border-neutral-100 bg-neutral-900 px-5 py-5 text-white sm:px-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div className="min-w-0">
              <Link
                href="/leagues"
                className="text-xs font-black uppercase tracking-wider text-red-200 transition hover:text-white"
              >
                Fantasy IQ Leagues
              </Link>
              <h1 className="mt-1 truncate text-3xl font-black tracking-tight text-white sm:text-4xl">
                {league.name}
              </h1>
              <p className="mt-2 text-sm font-semibold leading-6 text-neutral-300">
                {league.season} / {league.team_count} teams /{" "}
                {formatScoringFormat(league.scoring_format)} /{" "}
                {formatDraftType(league.draft_type)}
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <StatusBadge tone="light">
                {formatLeagueStatus(league.status)}
              </StatusBadge>
              <StatusBadge tone="red">
                Native League
              </StatusBadge>
            </div>
          </div>
        </div>

        <LeagueNavigation leagueId={league.id} />
      </div>

      <div className="mt-6">{children}</div>
    </section>
  );
}

export function LeagueNavigation({
  leagueId,
}: {
  leagueId: number;
}) {
  const pathname = usePathname();
  const basePath = `/leagues/${leagueId}`;

  return (
    <nav className="nav-scrollbar flex gap-1 overflow-x-auto border-b border-neutral-100 bg-white px-3 py-3">
      {LEAGUE_NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const href = item.segment
          ? `${basePath}/${item.segment}`
          : basePath;
        const isActive = pathname === href;

        return (
          <Link
            key={item.label}
            href={href}
            className={[
              "flex shrink-0 items-center gap-2 rounded-lg border px-3 py-2 text-sm font-black transition",
              isActive
                ? "border-red-700 bg-red-700 text-white"
                : "border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50",
            ].join(" ")}
          >
            <Icon size={16} />
            <span>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

export function LeagueMetric({
  icon,
  label,
  value,
}: {
  icon?: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-2 text-neutral-500">
        {icon ?? <BarChart3 size={16} />}
        <p className="text-xs font-black uppercase tracking-wider">
          {label}
        </p>
      </div>
      <p className="mt-2 text-xl font-black text-neutral-950">
        {value}
      </p>
    </div>
  );
}
