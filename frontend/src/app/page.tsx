"use client";

import Link from "next/link";
import type { ComponentType } from "react";
import {
  useCallback,
  useEffect,
  useState,
} from "react";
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
  Trophy,
  LoaderCircle,
} from "lucide-react";

import { useAutoRefresh } from "@/hooks/use-auto-refresh";
import { useAuth } from "@/components/auth/auth-provider";
import { listFantasyLeagues } from "@/lib/fantasy-team-api";
import {
  formatScoringFormat,
  getReadableErrorMessage,
} from "@/lib/league-format";
import { fetchNewsDigest } from "@/lib/news-api";
import type { FantasyLeague } from "@/types/fantasy-team";
import type {
  NewsDigestResponse,
  NewsItem,
} from "@/types/news";

const NEWS_REFRESH_INTERVAL_MS =
  15 * 60 * 1000;

const quickLinks = [
  { label: "Native leagues", href: "/leagues", icon: Trophy },
  { label: "Search players", href: "/players", icon: Search },
  { label: "Fantasy leaders", href: "/leaders", icon: BarChart3 },
  { label: "Compare players", href: "/compare", icon: ArrowLeftRight },
  { label: "Trade analyzer", href: "/trade-analyzer", icon: Shield },
];

const workflowCards = [
  {
    label: "Manage",
    title: "Open leagues",
    detail: "Create, select, and configure native Fantasy IQ leagues",
    href: "/leagues",
    icon: Trophy,
  },
  {
    label: "Research",
    title: "Find a player",
    detail: "Name, team, and position filters",
    href: "/players",
    icon: Search,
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
  const { session } = useAuth();
  const [leagues, setLeagues] = useState<
    FantasyLeague[]
  >([]);
  const [isLeaguesLoading, setIsLeaguesLoading] =
    useState(true);
  const [leaguesError, setLeaguesError] =
    useState("");
  const [newsDigest, setNewsDigest] =
    useState<NewsDigestResponse | null>(null);
  const [isNewsLoading, setIsNewsLoading] =
    useState(true);
  const [newsError, setNewsError] =
    useState("");

  const loadNews = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const digest = await fetchNewsDigest(
          signal,
        );
        setNewsDigest(digest);
        setNewsError("");
      } catch (error) {
        if (
          error instanceof DOMException &&
          error.name === "AbortError"
        ) {
          return;
        }

        console.error(error);
        setNewsError(
          getReadableNewsError(error),
        );
      } finally {
        setIsNewsLoading(false);
      }
    },
    [],
  );

  const loadLeagues = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const nextLeagues =
          await listFantasyLeagues(signal);
        setLeagues(nextLeagues);
        setLeaguesError("");
      } catch (error) {
        if (
          error instanceof DOMException &&
          error.name === "AbortError"
        ) {
          return;
        }

        console.error(error);
        setLeaguesError(
          getReadableErrorMessage(
            error,
            "Leagues could not be loaded.",
          ),
        );
      } finally {
        setIsLeaguesLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void loadNews(controller.signal);

      if (session) {
        void loadLeagues(controller.signal);
      } else {
        setIsLeaguesLoading(false);
      }
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [loadLeagues, loadNews, session]);

  useAutoRefresh({
    enabled: true,
    intervalMs: NEWS_REFRESH_INTERVAL_MS,
    onRefresh: loadNews,
  });

  const primaryLeague = leagues[0] ?? null;

  return (
    <section className="mx-auto max-w-7xl">
      <div className="surface mb-5 overflow-hidden">
        <div className="border-b border-neutral-100 px-5 py-4">
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            NFL Fantasy Intelligence
          </p>
          <h1 className="mt-1 text-4xl font-black tracking-tight text-neutral-950">
            Fantasy IQ
          </h1>
        </div>

        <div className="grid divide-y divide-neutral-100 text-xs font-black uppercase tracking-wide text-neutral-700 sm:grid-cols-4 sm:divide-x sm:divide-y-0">
          {scoreTiles.map((tile) => (
            <div key={tile.label} className="flex items-center gap-3 px-5 py-4">
              <span className="rounded-md bg-neutral-900 px-2.5 py-1 text-white">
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

      {session ? (
        <LeagueAccessPanel
          league={primaryLeague}
          leagueCount={leagues.length}
          isLoading={isLeaguesLoading}
          error={leaguesError}
        />
      ) : (
        <div className="surface mb-5 overflow-hidden border-red-200">
          <div className="flex flex-col gap-4 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-xs font-black uppercase tracking-wider text-red-700">
                Account Required
              </p>
              <h2 className="mt-1 text-2xl font-black text-neutral-950">
                Sign in to open your leagues
              </h2>
              <p className="mt-1 text-sm font-semibold text-neutral-500">
                Fantasy IQ now uses your account to show only your leagues,
                teams, and commissioner tools.
              </p>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              <Link
                href="/login"
                className="inline-flex min-h-11 items-center justify-center rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
              >
                Sign In
              </Link>
              <Link
                href="/register"
                className="inline-flex min-h-11 items-center justify-center rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
              >
                Create Account
              </Link>
            </div>
          </div>
        </div>
      )}

      <div className="mt-5 grid gap-5 lg:grid-cols-[230px_minmax(0,1fr)_270px]">
        <aside className="space-y-5">
          <div className="surface overflow-hidden">
            <div className="border-b border-neutral-100 px-4 py-3">
              <h2 className="text-sm font-black uppercase text-neutral-950">
                Quick Links
              </h2>
            </div>

            <div className="divide-y divide-neutral-100">
              {quickLinks.map((item) => {
                const Icon = item.icon;

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="flex items-center justify-between gap-3 px-4 py-3 text-sm font-bold text-neutral-900 transition hover:bg-red-50 hover:text-red-700"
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

          <div className="surface p-4">
            <p className="text-xs font-black uppercase tracking-wide text-red-700">
              League Tools
            </p>
            <h2 className="mt-2 text-lg font-black text-neutral-950">
              Native league hub
            </h2>
            <p className="mt-2 text-sm leading-6 text-neutral-600">
              Create leagues, open dashboards, edit settings, and route into
              draft, roster, players, matchups, and standings.
            </p>
            <Link
              href="/leagues"
              className="mt-4 inline-flex items-center gap-2 text-sm font-black uppercase text-red-700"
            >
              Open leagues
              <ChevronRight size={16} />
            </Link>
          </div>
        </aside>

        <div className="space-y-5">
          <article className="surface overflow-hidden">
            <div className="grid min-h-[320px] lg:grid-cols-[1fr_240px]">
              <div className="relative flex flex-col justify-end overflow-hidden bg-[#070b1a] p-5 text-white sm:p-7">
                <div className="absolute inset-0 opacity-55">
                  <div className="h-full w-full bg-[linear-gradient(135deg,#7f1d1d_0%,#111827_48%,#083344_100%)]" />
                </div>

                <div className="relative">
                  <p className="text-xs font-black uppercase tracking-[0.22em] text-cyan-300">
                    Elite NFL Command Center
                  </p>
                  <h2 className="mt-2 max-w-2xl text-3xl font-black leading-tight tracking-tight text-white sm:text-5xl">
                    Run native leagues and every NFL fantasy decision from one
                    command center.
                  </h2>
                  <p className="mt-4 max-w-xl text-sm leading-6 text-neutral-200 sm:text-base">
                    Create a Fantasy IQ league, manage settings, launch drafts,
                    search players, and prepare for matchups without leaving the
                    platform.
                  </p>
                  <Link
                    href="/leagues"
                    className="mt-5 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-xs font-black uppercase tracking-wide text-white transition hover:bg-red-800 sm:w-auto"
                  >
                    Open Leagues
                    <ChevronRight size={17} />
                  </Link>
                </div>
              </div>

              <div className="divide-y divide-neutral-100 bg-white">
                {[
                  ["Native Leagues", "Create and manage Fantasy IQ leagues", "/leagues"],
                  ["Player Search", "Find NFL profiles fast", "/players"],
                  ["Leaders", "Rank fantasy production", "/leaders"],
                ].map(([label, detail, href]) => (
                  <Link
                    key={href}
                    href={href}
                    className="block p-4 transition hover:bg-neutral-50"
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
                className="surface p-4 transition hover:border-red-200 hover:shadow-md"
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
                    <div className="rounded-lg bg-neutral-900 p-2 text-white">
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

        <aside className="space-y-5">
          <div className="surface overflow-hidden">
            <div className="flex items-center gap-2 border-b border-neutral-100 px-4 py-3">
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
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-neutral-900 text-xs font-black text-white">
                    {step}
                  </span>
                  <span className="text-sm font-bold text-neutral-800">
                    {label}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="surface p-4">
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

          <NewswirePanel
            digest={newsDigest}
            isLoading={isNewsLoading}
            error={newsError}
          />
        </aside>
      </div>
    </section>
  );
}

function LeagueAccessPanel({
  league,
  leagueCount,
  isLoading,
  error,
}: {
  league: FantasyLeague | null;
  leagueCount: number;
  isLoading: boolean;
  error: string;
}) {
  return (
    <div className="surface mb-5 overflow-hidden border-red-200">
      <div className="grid gap-0 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="flex min-w-0 items-start gap-4 px-5 py-5 sm:px-6">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-red-700 text-white">
            <Trophy size={23} />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Native League Access
            </p>
            {isLoading ? (
              <div className="mt-2 flex items-center gap-2 font-semibold text-neutral-600">
                <LoaderCircle
                  size={18}
                  className="animate-spin"
                />
                Loading leagues...
              </div>
            ) : league ? (
              <>
                <h2 className="mt-1 truncate text-2xl font-black text-neutral-950">
                  Continue {league.name}
                </h2>
                <p className="mt-1 text-sm font-semibold text-neutral-500">
                  {league.season} / {league.team_count} teams /{" "}
                  {formatScoringFormat(league.scoring_format)}
                  {leagueCount > 1
                    ? ` / ${leagueCount} leagues saved`
                    : ""}
                </p>
              </>
            ) : (
              <>
                <h2 className="mt-1 text-2xl font-black text-neutral-950">
                  Start a Fantasy IQ league
                </h2>
                <p className="mt-1 text-sm font-semibold text-neutral-500">
                  Create a native league, then use the league dashboard as your
                  home base.
                </p>
              </>
            )}
            {error && (
              <p className="mt-2 text-sm font-semibold text-red-700">
                {error}
              </p>
            )}
          </div>
        </div>

        <div className="grid gap-2 border-t border-neutral-100 px-5 py-4 sm:grid-cols-3 lg:min-w-[420px] lg:border-l lg:border-t-0">
          <Link
            href={league ? `/leagues/${league.id}` : "/leagues"}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
          >
            {league ? "Open League" : "Create League"}
            <ChevronRight size={17} />
          </Link>
          <Link
            href={league ? `/leagues/${league.id}/settings` : "/leagues"}
            className="inline-flex min-h-11 items-center justify-center rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
          >
            Settings
          </Link>
          <Link
            href="/leagues"
            className="inline-flex min-h-11 items-center justify-center rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
          >
            All Leagues
          </Link>
        </div>
      </div>
    </div>
  );
}

function NewswirePanel({
  digest,
  isLoading,
  error,
}: {
  digest: NewsDigestResponse | null;
  isLoading: boolean;
  error: string;
}) {
  const items = digest?.items ?? [];

  return (
    <div className="surface overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-neutral-100 px-3 py-2">
        <span className="flex items-center gap-2">
          <TrendingUp
            size={14}
            className="text-red-700"
          />
          <h2 className="text-xs font-black uppercase text-neutral-950">
            Newswire
          </h2>
        </span>
        <span className="text-[0.65rem] font-black uppercase tracking-wide text-neutral-400">
          15 min
        </span>
      </div>

      {digest?.ai_digest && (
        <div className="border-b border-neutral-100 bg-red-50/60 px-3 py-3">
          <p className="text-[0.68rem] font-black uppercase tracking-wide text-red-700">
            AI Digest
          </p>
          <p className="mt-1 text-xs font-semibold leading-5 text-neutral-800">
            {digest.ai_digest.result.summary}
          </p>
        </div>
      )}

      {error && (
        <div className="border-b border-neutral-100 px-3 py-2">
          <p className="text-xs font-semibold leading-5 text-red-700">
            {error}
          </p>
        </div>
      )}

      <div className="divide-y divide-neutral-100">
        {isLoading && items.length === 0 ? (
          <div className="px-3 py-3">
            <p className="text-xs font-semibold leading-5 text-neutral-500">
              Loading current headlines...
            </p>
          </div>
        ) : items.length > 0 ? (
          items.map((item) => (
            <NewsItemRow
              key={`${item.source}-${item.link}`}
              item={item}
            />
          ))
        ) : (
          <div className="px-3 py-3">
            <p className="text-xs font-semibold leading-5 text-neutral-500">
              No current headlines are available.
            </p>
          </div>
        )}
      </div>

      {digest && (
        <div className="border-t border-neutral-100 px-3 py-2">
          <p className="text-[0.65rem] font-black uppercase tracking-wide text-neutral-400">
            Updated {formatNewsTimestamp(digest.fetched_at)}
          </p>
        </div>
      )}
    </div>
  );
}

function NewsItemRow({
  item,
}: {
  item: NewsItem;
}) {
  return (
    <a
      href={item.link}
      target="_blank"
      rel="noreferrer"
      className="block px-3 py-2 transition hover:bg-neutral-50"
    >
      <p className="text-xs font-semibold leading-5 text-neutral-800">
        {item.title}
      </p>
      <p className="mt-1 truncate text-[0.65rem] font-black uppercase tracking-wide text-neutral-400">
        {item.source}
        {item.published_at
          ? ` / ${formatNewsTimestamp(item.published_at)}`
          : ""}
      </p>
    </a>
  );
}

function formatNewsTimestamp(value: string) {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function getReadableNewsError(
  error: unknown,
) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return "Current news could not be loaded.";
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
      className="surface p-5 transition hover:border-red-200 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-black uppercase tracking-wide text-red-700">
            {label}
          </p>
          <h2 className="mt-2 text-xl font-black text-neutral-950">{title}</h2>
        </div>
        <div className="rounded-lg bg-neutral-900 p-3 text-white">
          <Icon size={22} />
        </div>
      </div>
      <p className="mt-4 text-sm leading-6 text-neutral-600">{body}</p>
    </Link>
  );
}
