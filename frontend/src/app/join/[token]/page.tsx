"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  Shield,
  Trophy,
  Users,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import {
  acceptLeagueInvitation,
  previewLeagueInvitation,
} from "@/lib/fantasy-team-api";
import {
  formatDraftType,
  formatScoringFormat,
  getReadableErrorMessage,
  isAbortError,
} from "@/lib/league-format";
import { listNflTeams } from "@/lib/teams";
import type { LeagueInvitationPreview } from "@/types/fantasy-team";

export default function JoinLeaguePage() {
  const params = useParams<{ token: string }>();
  const router = useRouter();
  const { session, user, isLoading: isAuthLoading } = useAuth();
  const [preview, setPreview] =
    useState<LeagueInvitationPreview | null>(null);
  const [teamName, setTeamName] = useState("");
  const [favoriteNflTeam, setFavoriteNflTeam] =
    useState("");
  const [isLoadingPreview, setIsLoadingPreview] =
    useState(true);
  const [isAccepting, setIsAccepting] =
    useState(false);
  const [status, setStatus] = useState<
    "idle" | "accepted" | "error"
  >("idle");
  const [message, setMessage] = useState("");

  const joinPath = useMemo(
    () => `/join/${params.token}`,
    [params.token],
  );
  const authNext = encodeURIComponent(joinPath);
  const invitedEmail = preview?.invited_email.toLowerCase();
  const signedInEmail = user?.email.toLowerCase();
  const isWrongAccount = Boolean(
    session &&
      invitedEmail &&
      signedInEmail &&
      invitedEmail !== signedInEmail,
  );
  const suggestedTeamName = user
    ? `${user.display_name}'s Team`
    : "";
  const selectedFavoriteTeam =
    favoriteNflTeam ||
    user?.favorite_nfl_team ||
    "";
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setIsLoadingPreview(true);
      setMessage("");
      setStatus("idle");

      void previewLeagueInvitation(
        params.token,
        controller.signal,
      )
        .then((nextPreview) => {
          setPreview(nextPreview);
        })
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) {
            return;
          }

          console.error(requestError);
          setStatus("error");
          setMessage(
            getReadableErrorMessage(
              requestError,
              "Invitation could not be loaded.",
            ),
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setIsLoadingPreview(false);
          }
        });
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [params.token]);

  async function submitJoin(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    const submittedTeamName =
      teamName.trim() || suggestedTeamName;

    if (!submittedTeamName) {
      setStatus("error");
      setMessage("Team name is required.");
      return;
    }

    setIsAccepting(true);
    setStatus("idle");
    setMessage("");

    try {
      const result = await acceptLeagueInvitation(
        params.token,
        {
          team_name: submittedTeamName,
          favorite_nfl_team:
            selectedFavoriteTeam || null,
        },
      );
      setStatus("accepted");
      setMessage(
        `${result.team_name} joined ${preview?.league_name ?? "the league"}.`,
      );
      window.setTimeout(() => {
        router.push(`/leagues/${result.league_id}`);
      }, 900);
    } catch (requestError: unknown) {
      console.error(requestError);
      setStatus("error");
      setMessage(
        getReadableErrorMessage(
          requestError,
          "Invitation could not be accepted.",
        ),
      );
    } finally {
      setIsAccepting(false);
    }
  }

  return (
    <section className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-5xl items-center">
      <div className="grid w-full gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="surface flex min-h-[30rem] flex-col justify-end overflow-hidden bg-[#070b1a] p-8 text-white">
          <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-red-700">
            <Trophy size={23} />
          </div>
          <p className="mt-8 text-xs font-black uppercase tracking-[0.2em] text-cyan-300">
            League Invitation
          </p>
          <h1 className="mt-2 max-w-2xl text-5xl font-black tracking-tight">
            Join your Fantasy IQ league.
          </h1>
          <p className="mt-4 max-w-xl text-base font-semibold leading-7 text-neutral-300">
            Create your account, choose a team identity, then land directly
            inside the league dashboard.
          </p>
        </div>

        <div className="surface overflow-hidden">
          <div className="border-b border-neutral-100 px-5 py-5">
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Invite Link
            </p>
            <h2 className="mt-1 text-3xl font-black text-neutral-950">
              {preview?.league_name ?? "Fantasy IQ League"}
            </h2>
          </div>

          <div className="p-5">
            {isLoadingPreview || isAuthLoading ? (
              <LoadingMessage label="Loading invitation..." />
            ) : status === "error" && !preview ? (
              <ErrorBanner message={message} />
            ) : preview ? (
              <div className="space-y-5">
                <InviteSummary preview={preview} />

                {status === "accepted" && (
                  <div className="flex items-start gap-3 rounded-lg border border-green-200 bg-green-50 px-4 py-3 font-semibold text-green-700">
                    <CheckCircle2
                      size={18}
                      className="mt-0.5"
                    />
                    <p>{message}</p>
                  </div>
                )}

                {status === "error" && message && (
                  <ErrorBanner message={message} />
                )}

                {!session ? (
                  <CreateAccountPrompt
                    invitedEmail={preview.invited_email}
                    authNext={authNext}
                  />
                ) : isWrongAccount ? (
                  <ErrorBanner
                    message={`This invite is for ${preview.invited_email}. You are signed in as ${user?.email}. Sign out and use the invited email to join.`}
                  />
                ) : (
                  <form
                    onSubmit={submitJoin}
                    className="space-y-4"
                  >
                    <label className="block">
                      <span className="text-sm font-black text-neutral-700">
                        Team name
                      </span>
                      <input
                        value={teamName}
                        placeholder={suggestedTeamName}
                        onChange={(event) =>
                          setTeamName(
                            event.target.value,
                          )
                        }
                        className="field-control mt-2 px-4 py-3 font-semibold"
                      />
                    </label>

                    <label className="block">
                      <span className="text-sm font-black text-neutral-700">
                        Team badge
                      </span>
                      <select
                        value={selectedFavoriteTeam}
                        onChange={(event) =>
                          setFavoriteNflTeam(
                            event.target.value,
                          )
                        }
                        className="field-control mt-2 px-4 py-3 font-semibold"
                      >
                        <option value="">
                          No NFL team selected
                        </option>
                        {listNflTeams().map((team) => (
                          <option
                            key={team.abbreviation}
                            value={team.abbreviation}
                          >
                            {team.fullName}
                          </option>
                        ))}
                      </select>
                    </label>

                    <button
                      type="submit"
                      disabled={isAccepting}
                      className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400"
                    >
                      {isAccepting ? (
                        <LoaderCircle
                          size={17}
                          className="animate-spin"
                        />
                      ) : (
                        <Shield size={17} />
                      )}
                      Join League and Open Dashboard
                    </button>
                  </form>
                )}
              </div>
            ) : (
              <ErrorBanner message="Invitation could not be loaded." />
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

function InviteSummary({
  preview,
}: {
  preview: LeagueInvitationPreview;
}) {
  return (
    <div className="grid gap-3">
      <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
        <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
          Invited email
        </p>
        <p className="mt-1 break-all font-black text-neutral-950">
          {preview.invited_email}
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <InviteMetric
          label="Season"
          value={String(preview.season)}
        />
        <InviteMetric
          label="Teams"
          value={String(preview.team_count)}
        />
        <InviteMetric
          label="Scoring"
          value={formatScoringFormat(
            preview.scoring_format,
          )}
        />
      </div>

      <div className="flex items-center gap-2 rounded-lg bg-red-50 px-4 py-3 text-sm font-semibold text-red-800">
        <Users size={17} />
        {formatDraftType(preview.draft_type)} draft league. Invitees join as
        members with full league access except rule and settings edits.
      </div>
    </div>
  );
}

function CreateAccountPrompt({
  invitedEmail,
  authNext,
}: {
  invitedEmail: string;
  authNext: string;
}) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4">
      <p className="font-black text-neutral-950">
        Create an account to join
      </p>
      <p className="mt-2 text-sm font-semibold leading-6 text-neutral-700">
        Use {invitedEmail} so Fantasy IQ can match this invite to your account.
      </p>
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <Link
          href={`/register?next=${authNext}&email=${encodeURIComponent(invitedEmail)}`}
          className="inline-flex min-h-11 items-center justify-center rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
        >
          Create Account
        </Link>
        <Link
          href={`/login?next=${authNext}&email=${encodeURIComponent(invitedEmail)}`}
          className="inline-flex min-h-11 items-center justify-center rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
        >
          Sign In
        </Link>
      </div>
    </div>
  );
}

function InviteMetric({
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

function LoadingMessage({
  label,
}: {
  label: string;
}) {
  return (
    <div className="flex items-center gap-3 font-semibold text-neutral-600">
      <LoaderCircle
        size={22}
        className="animate-spin"
      />
      {label}
    </div>
  );
}

function ErrorBanner({
  message,
}: {
  message: string;
}) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 font-semibold text-red-700">
      <AlertCircle
        size={18}
        className="mt-0.5 shrink-0"
      />
      <p>{message}</p>
    </div>
  );
}
