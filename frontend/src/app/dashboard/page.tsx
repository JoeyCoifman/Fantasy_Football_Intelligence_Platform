"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ChevronRight,
  LoaderCircle,
  Plus,
  Trophy,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import {
  fetchMyLeagueTeam,
  listFantasyLeagues,
} from "@/lib/fantasy-team-api";
import {
  formatLeagueStatus,
  formatScoringFormat,
  getReadableErrorMessage,
  isAbortError,
} from "@/lib/league-format";
import type {
  FantasyLeague,
  FantasyTeamDetailResponse,
} from "@/types/fantasy-team";

type LeagueDashboardRow = {
  league: FantasyLeague;
  team: FantasyTeamDetailResponse | null;
};

export default function DashboardPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<
    LeagueDashboardRow[]
  >([]);
  const [isLoading, setIsLoading] =
    useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setIsLoading(true);
      setError("");

      void loadDashboard(controller.signal)
        .then(setRows)
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) {
            return;
          }

          console.error(requestError);
          setError(
            getReadableErrorMessage(
              requestError,
              "Dashboard could not be loaded.",
            ),
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setIsLoading(false);
          }
        });
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const displayName = useMemo(
    () =>
      user?.display_name ||
      user?.email?.split("@")[0] ||
      "Fantasy IQ",
    [user],
  );

  return (
    <section className="mx-auto max-w-7xl">
      <div className="surface overflow-hidden">
        <div className="flex flex-col gap-4 border-b border-neutral-100 bg-[linear-gradient(180deg,#ffffff,#f8fafc)] px-5 py-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Account Dashboard
            </p>
            <h1 className="mt-1 text-4xl font-black tracking-tight text-neutral-950">
              Welcome, {displayName}
            </h1>
            <p className="mt-2 text-sm font-semibold leading-6 text-neutral-500">
              Open your leagues, teams, drafts, and commissioner tools from
              your Fantasy IQ account.
            </p>
          </div>

          <Link
            href="/leagues"
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
          >
            <Plus size={17} />
            Create League
          </Link>
        </div>
      </div>

      {error && (
        <div className="mt-5 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5"
          />
          <p>{error}</p>
        </div>
      )}

      <div className="mt-6">
        {isLoading ? (
          <div className="surface flex min-h-48 items-center justify-center">
            <div className="flex items-center gap-3 font-semibold text-neutral-600">
              <LoaderCircle
                className="animate-spin"
                size={22}
              />
              Loading your leagues...
            </div>
          </div>
        ) : rows.length === 0 ? (
          <div className="surface p-8 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-lg bg-neutral-900 text-white">
              <Trophy size={25} />
            </div>
            <h2 className="mt-4 text-2xl font-black text-neutral-950">
              Create your first Fantasy IQ league
            </h2>
            <p className="mx-auto mt-2 max-w-xl text-sm font-semibold leading-6 text-neutral-500">
              Once you create or join a league, it will appear here with your
              role and assigned team.
            </p>
            <Link
              href="/leagues"
              className="mt-5 inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
            >
              Create League
              <ChevronRight size={17} />
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {rows.map(({ league, team }) => (
              <Link
                key={league.id}
                href={`/leagues/${league.id}`}
                className="surface block overflow-hidden transition hover:-translate-y-0.5 hover:border-red-200"
              >
                <div className="flex items-start justify-between gap-4 border-b border-neutral-100 px-5 py-5">
                  <div className="min-w-0">
                    <p className="text-xs font-black uppercase tracking-wider text-red-700">
                      {formatLeagueStatus(
                        league.current_user_role ?? "member",
                      )}
                    </p>
                    <h2 className="mt-1 truncate text-2xl font-black text-neutral-950">
                      {league.name}
                    </h2>
                    <p className="mt-2 text-sm font-semibold text-neutral-500">
                      {team?.team.name ??
                        "No team assigned yet"}
                    </p>
                  </div>
                  <div className="rounded-lg bg-neutral-900 p-2 text-white">
                    <ChevronRight size={20} />
                  </div>
                </div>

                <div className="grid gap-3 p-5 sm:grid-cols-3">
                  <DashboardMetric
                    label="Season"
                    value={String(league.season)}
                  />
                  <DashboardMetric
                    label="Scoring"
                    value={formatScoringFormat(
                      league.scoring_format,
                    )}
                  />
                  <DashboardMetric
                    label="League size"
                    value={`${league.team_count}`}
                  />
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

async function loadDashboard(
  signal?: AbortSignal,
): Promise<LeagueDashboardRow[]> {
  const leagues = await listFantasyLeagues(signal);

  return Promise.all(
    leagues.map(async (league) => {
      try {
        const team = await fetchMyLeagueTeam(
          league.id,
          signal,
        );
        return { league, team };
      } catch {
        return { league, team: null };
      }
    }),
  );
}

function DashboardMetric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-neutral-50 px-3 py-3">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>
      <p className="mt-1 font-black text-neutral-950">
        {value}
      </p>
    </div>
  );
}
