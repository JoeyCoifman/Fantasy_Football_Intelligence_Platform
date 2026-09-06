"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  useEffect,
  useState,
} from "react";
import {
  AlertCircle,
  ChevronRight,
  LoaderCircle,
  Plus,
  Users,
} from "lucide-react";

import { LeagueSettingsEditor } from "@/components/league/league-settings-editor";
import {
  EmptyState,
  PageHeader,
} from "@/components/platform-ui";
import {
  createFantasyLeague,
  listMyLeagueInvitations,
  listFantasyLeagues,
} from "@/lib/fantasy-team-api";
import {
  DEFAULT_NATIVE_LEAGUE,
  formatDraftType,
  formatLeagueStatus,
  formatScoringFormat,
  getReadableErrorMessage,
  isAbortError,
} from "@/lib/league-format";
import type {
  FantasyLeague,
  FantasyLeagueCreate,
  FantasyLeagueUpdate,
  MyLeagueInvitation,
} from "@/types/fantasy-team";

export default function LeaguesPage() {
  const router = useRouter();
  const [leagues, setLeagues] = useState<
    FantasyLeague[]
  >([]);
  const [pendingInvitations, setPendingInvitations] =
    useState<MyLeagueInvitation[]>([]);
  const [draftLeague, setDraftLeague] =
    useState<FantasyLeagueCreate>({
      ...DEFAULT_NATIVE_LEAGUE,
    });
  const [isLoading, setIsLoading] =
    useState(true);
  const [isCreating, setIsCreating] =
    useState(false);
  const [showCreate, setShowCreate] =
    useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function refreshLeagues(
    signal?: AbortSignal,
  ) {
    setIsLoading(true);
    setError("");

    try {
      const [nextLeagues, nextInvitations] =
        await Promise.all([
          listFantasyLeagues(signal),
          listMyLeagueInvitations(signal),
        ]);
      setLeagues(nextLeagues);
      setPendingInvitations(nextInvitations);
    } catch (requestError) {
      if (isAbortError(requestError)) {
        return;
      }

      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "Leagues could not be loaded.",
        ),
      );
    } finally {
      if (!signal?.aborted) {
        setIsLoading(false);
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController();

    const timer = window.setTimeout(() => {
      void refreshLeagues(controller.signal);
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  function updateDraftLeague(
    values: FantasyLeagueUpdate,
  ) {
    setDraftLeague((currentLeague) => ({
      ...currentLeague,
      ...values,
    }));
    setMessage("");
    setError("");
  }

  async function submitCreateLeague() {
    if (!draftLeague.name.trim()) {
      setError("League name cannot be blank.");
      return;
    }

    setIsCreating(true);
    setError("");
    setMessage("");

    try {
      const createdLeague =
        await createFantasyLeague({
          ...draftLeague,
          name: draftLeague.name.trim(),
          provider: "manual",
          external_league_id: null,
          status: draftLeague.status || "active",
        });

      setLeagues((currentLeagues) => [
        createdLeague,
        ...currentLeagues,
      ]);
      setDraftLeague({
        ...DEFAULT_NATIVE_LEAGUE,
        name: "Home League",
      });
      setShowCreate(false);
      setMessage("League created.");
      router.push(`/leagues/${createdLeague.id}`);
    } catch (requestError) {
      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "League could not be created.",
        ),
      );
    } finally {
      setIsCreating(false);
    }
  }

  return (
    <section className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="Native Leagues"
        title="Leagues"
        description="Open leagues you have joined, finish pending invitations, or create a new Fantasy IQ league."
        action={
          <button
            type="button"
            onClick={() =>
              setShowCreate((current) => !current)
            }
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
          >
            <Plus size={17} />
            Create League
          </button>
        }
      />

      {message && (
        <div className="mt-5 rounded-lg border border-green-200 bg-green-50 px-5 py-4 font-semibold text-green-700">
          {message}
        </div>
      )}

      {error && (
        <div className="mt-5 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0"
          />
          <p>{error}</p>
        </div>
      )}

      {showCreate && (
        <div className="mt-6">
          <LeagueSettingsEditor
            league={draftLeague}
            submitLabel="Create League"
            isSaving={isCreating}
            onUpdate={updateDraftLeague}
            onSubmit={submitCreateLeague}
          />
        </div>
      )}

      <div className="mt-6">
        {pendingInvitations.length > 0 && (
          <div className="mb-5 grid gap-3">
            {pendingInvitations.map((invitation) => (
              <Link
                key={invitation.token}
                href={`/join/${invitation.token}`}
                className="surface flex flex-col gap-4 border-red-200 p-5 transition hover:border-red-300 hover:bg-red-50 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="text-xs font-black uppercase tracking-wider text-red-700">
                    Pending Invitation
                  </p>
                  <h2 className="mt-1 text-xl font-black text-neutral-950">
                    {invitation.league_name}
                  </h2>
                  <p className="mt-1 text-sm font-semibold text-neutral-500">
                    Finish joining with {invitation.invited_email}.
                  </p>
                </div>
                <span className="inline-flex min-h-11 items-center justify-center rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white">
                  Complete Join
                </span>
              </Link>
            ))}
          </div>
        )}

        {isLoading ? (
          <div className="surface flex min-h-48 items-center justify-center">
            <div className="flex items-center gap-3 font-semibold text-neutral-600">
              <LoaderCircle
                className="animate-spin"
                size={22}
              />
              Loading leagues...
            </div>
          </div>
        ) : leagues.length === 0 ? (
          <EmptyState message="No joined leagues yet. Complete a pending invitation or create a league." />
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {leagues.map((league) => (
              <Link
                key={league.id}
                href={`/leagues/${league.id}`}
                className="surface group block overflow-hidden transition hover:-translate-y-0.5 hover:border-red-200"
              >
                <div className="flex items-start justify-between gap-4 border-b border-neutral-100 px-5 py-5">
                  <div className="min-w-0">
                    <p className="text-xs font-black uppercase tracking-wider text-red-700">
                      {league.season} Season
                    </p>
                    <h2 className="mt-1 truncate text-2xl font-black text-neutral-950">
                      {league.name}
                    </h2>
                    <p className="mt-2 text-sm font-semibold text-neutral-500">
                      {formatLeagueStatus(league.status)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-neutral-900 p-2 text-white transition group-hover:bg-red-700">
                    <ChevronRight size={20} />
                  </div>
                </div>

                <div className="grid gap-3 p-5 sm:grid-cols-3">
                  <LeagueCardMetric
                    label="Teams"
                    value={`${league.team_count}`}
                  />
                  <LeagueCardMetric
                    label="Scoring"
                    value={formatScoringFormat(
                      league.scoring_format,
                    )}
                  />
                  <LeagueCardMetric
                    label="Draft"
                    value={`${formatDraftType(league.draft_type)} / ${league.draft_rounds}`}
                  />
                </div>

                <div className="flex items-center gap-2 border-t border-neutral-100 px-5 py-4 text-sm font-black text-neutral-700">
                  <Users size={17} />
                  Open league dashboard
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function LeagueCardMetric({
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
