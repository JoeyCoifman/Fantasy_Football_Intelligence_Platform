"use client";

import Link from "next/link";
import {
  type FormEvent,
  useEffect,
  useState,
} from "react";
import {
  AlertCircle,
  ClipboardList,
  Copy,
  LoaderCircle,
  MailPlus,
  MessageSquarePlus,
  Search,
  Settings,
  Shield,
  Trophy,
  Users,
  Activity,
  ArrowLeftRight,
  Bell,
  CalendarPlus,
  Trash2,
} from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import { LeagueMetric } from "@/components/league/league-navigation";
import { EmptyState } from "@/components/platform-ui";
import {
  createLeagueCommissionerRequest,
  createLeagueInvitation,
  getLeagueDraftState,
  listLeagueMembers,
  listLeagueCommissionerRequests,
  updateLeagueCommissionerRequest,
  getLeagueOverview,
  generateLeagueSchedule,
  removeLeagueMember,
} from "@/lib/fantasy-team-api";
import {
  countStarterSlots,
  formatDraftType,
  formatLeagueStatus,
  formatRosterSummary,
  formatScoringFormat,
  getReadableErrorMessage,
  isAbortError,
} from "@/lib/league-format";
import type {
  FantasyLeague,
  LeagueCommissionerRequest,
  LeagueCommissionerRequestStatus,
  LeagueCommissionerRequestType,
  LeagueDraftState,
  LeagueInvitationResponse,
  LeagueMember,
} from "@/types/fantasy-team";
import type { LeagueOverview } from "@/types/league-season";

export default function LeagueHomePage() {
  return (
    <LeagueDataPage>
      {(league) => <LeagueDashboard league={league} />}
    </LeagueDataPage>
  );
}

function LeagueDashboard({
  league,
}: {
  league: FantasyLeague;
}) {
  const isCommissioner =
    league.current_user_role === "commissioner";
  const [draftState, setDraftState] =
    useState<LeagueDraftState | null>(null);
  const [draftStateError, setDraftStateError] =
    useState("");
  const [overview, setOverview] =
    useState<LeagueOverview | null>(null);
  const [isGeneratingSchedule, setIsGeneratingSchedule] = useState(false);
  const [scheduleNotice, setScheduleNotice] = useState("");

  async function buildSchedule() {
    setIsGeneratingSchedule(true);
    setScheduleNotice("");
    try {
      const result = await generateLeagueSchedule(league.id);
      setScheduleNotice(result.matchups_created ? `${result.matchups_created} matchups generated for this league.` : "The league schedule is already current.");
      setOverview(await getLeagueOverview(league.id));
    } catch (requestError) {
      setScheduleNotice(getReadableErrorMessage(requestError, "Schedule could not be generated."));
    } finally {
      setIsGeneratingSchedule(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();

    function loadDraftState() {
      void getLeagueDraftState(
        league.id,
        controller.signal,
      )
        .then((nextState) => {
          setDraftState(nextState);
          setDraftStateError("");
        })
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) {
            return;
          }

          console.error(requestError);
          setDraftStateError(
            getReadableErrorMessage(
              requestError,
              "Draft status could not be loaded.",
            ),
          );
        });
    }

    loadDraftState();
    const interval = window.setInterval(
      loadDraftState,
      2500,
    );

    return () => {
      window.clearInterval(interval);
      controller.abort();
    };
  }, [league.id]);

  useEffect(() => {
    const controller = new AbortController();
    function loadOverview() {
      void getLeagueOverview(league.id, controller.signal)
        .then(setOverview)
        .catch((requestError) => {
          if (!isAbortError(requestError)) console.error(requestError);
        });
    }
    loadOverview();
    const interval = window.setInterval(loadOverview, 15000);
    return () => { window.clearInterval(interval); controller.abort(); };
  }, [league.id]);

  const links = [
    {
      label: "My Team",
      href: `/leagues/${league.id}/team`,
      icon: Users,
      detail:
        "Open the team owned by your authenticated user in this league.",
    },
    {
      label: "Matchup",
      href: `/leagues/${league.id}/matchup`,
      icon: Shield,
      detail:
        "Weekly matchup pages will use native scoring after schedules exist.",
    },
    {
      label: "Players",
      href: `/leagues/${league.id}/players`,
      icon: Search,
      detail:
        "Browse player data in this league context.",
    },
    {
      label: "Standings",
      href: `/leagues/${league.id}/standings`,
      icon: Trophy,
      detail:
        "Standings appear after records are generated.",
    },
    {
      label: "Draft",
      href: `/leagues/${league.id}/draft`,
      icon: ClipboardList,
      detail:
        "Connect this league to the existing Draft Assistant.",
    },
    {
      label: "Settings",
      href: `/leagues/${league.id}/settings`,
      icon: Settings,
      detail: isCommissioner
        ? "Edit scoring, roster, draft, waiver, and playoff settings."
        : "Review this league's settings.",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
        <LeagueMetric
          label="Season"
          value={String(league.season)}
        />
        <LeagueMetric
          label="League size"
          value={`${league.team_count} teams`}
        />
        <LeagueMetric
          label="Scoring"
          value={formatScoringFormat(
            league.scoring_format,
          )}
        />
        <LeagueMetric
          label="Draft"
          value={`${formatDraftType(league.draft_type)} / ${league.draft_rounds}`}
        />
        <LeagueMetric
          label="Status"
          value={formatLeagueStatus(league.status)}
        />
        <LeagueMetric
          label="Your role"
          value={formatLeagueStatus(
            league.current_user_role ?? "member",
          )}
        />
      </div>

      <LeagueDraftStatusPanel
        league={league}
        draftState={draftState}
        error={draftStateError}
      />

      {isCommissioner && (
        <div className="surface flex flex-col gap-4 border-l-4 border-l-red-700 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div><p className="text-xs font-black uppercase text-red-700">Season schedule</p><p className="mt-1 font-black text-neutral-950">Generate matchups for all {league.team_count} teams</p>{scheduleNotice && <p className="mt-1 text-sm font-semibold text-neutral-600">{scheduleNotice}</p>}</div>
          <button type="button" onClick={() => void buildSchedule()} disabled={isGeneratingSchedule} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-neutral-950 px-5 py-3 text-sm font-black text-white disabled:bg-neutral-400">{isGeneratingSchedule ? <LoaderCircle className="animate-spin" size={17} /> : <CalendarPlus size={17} />} Build League Schedule</button>
        </div>
      )}

      {league.commissioner_note && (
        <div className="border-l-4 border-red-700 bg-white px-5 py-4 shadow-sm">
          <p className="text-xs font-black uppercase text-red-700">
            Commissioner Note
          </p>
          <p className="mt-2 whitespace-pre-wrap font-semibold leading-6 text-neutral-800">
            {league.commissioner_note}
          </p>
        </div>
      )}

      {overview && <LeagueSeasonSnapshot league={league} overview={overview} />}

      <div className="surface overflow-hidden">
        <div className="border-b border-neutral-100 px-5 py-5">
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            League Command Center
          </p>
          <h2 className="mt-1 text-2xl font-black text-neutral-950">
            Dashboard
          </h2>
        </div>

        <div className="grid gap-4 p-5 lg:grid-cols-2">
          <div className="rounded-lg bg-neutral-50 p-4">
            <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
              Roster configuration
            </p>
            <p className="mt-2 font-semibold leading-6 text-neutral-800">
              {formatRosterSummary(league)}
            </p>
          </div>
          <div className="rounded-lg bg-neutral-50 p-4">
            <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
              Native scoring foundation
            </p>
            <p className="mt-2 font-semibold leading-6 text-neutral-800">
              {countStarterSlots(league)} starters score from
              WeeklyFantasyStat using the league numerical scoring
              settings.
            </p>
          </div>
        </div>
      </div>

      <LeagueMembersPanel league={league} />

      <CommissionerRequestsPanel league={league} />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {links.map((item) => {
          const Icon = item.icon;

          return (
            <Link
              key={item.href}
              href={item.href}
              className="surface block p-5 transition hover:-translate-y-0.5 hover:border-red-200"
            >
              <div className="flex items-center gap-3">
                <div className="rounded-lg bg-neutral-900 p-2 text-white">
                  <Icon size={19} />
                </div>
                <h3 className="text-xl font-black text-neutral-950">
                  {item.label}
                </h3>
              </div>
              <p className="mt-3 text-sm font-semibold leading-6 text-neutral-500">
                {item.detail}
              </p>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

function LeagueSeasonSnapshot({
  league,
  overview,
}: {
  league: FantasyLeague;
  overview: LeagueOverview;
}) {
  const hasRecordedResults = overview.standings.some((standing) => standing.wins || standing.losses || standing.ties || standing.points_for || standing.points_against);
  return (
    <div className="grid gap-4 xl:grid-cols-[1.3fr_1fr]">
      <div className="surface overflow-hidden">
        <div className="flex items-center justify-between border-b border-neutral-100 px-5 py-4">
          <div><p className="text-xs font-black uppercase text-red-700">Week {overview.current_week}</p><h2 className="mt-1 text-xl font-black text-neutral-950">Current Matchup</h2></div>
          <Link href={`/leagues/${league.id}/matchup`} className="text-sm font-black text-red-700">Open Matchup</Link>
        </div>
        {overview.current_matchup ? (
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-4 px-5 py-6">
            <div><p className="font-black text-neutral-950">{overview.current_matchup.team_a.team_name}</p><p className="mt-2 text-3xl font-black">{overview.current_matchup.team_a.score.toFixed(2)}</p></div>
            <p className="text-xs font-black uppercase text-neutral-400">vs</p>
            <div className="text-right"><p className="font-black text-neutral-950">{overview.current_matchup.team_b.team_name}</p><p className="mt-2 text-3xl font-black">{overview.current_matchup.team_b.score.toFixed(2)}</p></div>
          </div>
        ) : <div className="p-5"><EmptyState message="No matchup is scheduled for the current week." /></div>}
        <div className="grid grid-cols-3 border-t border-neutral-100 bg-neutral-50">
          <SnapshotAlert icon={<ArrowLeftRight size={16} />} label="Trades" value={overview.pending_trades} />
          <SnapshotAlert icon={<Activity size={16} />} label="Waivers" value={overview.pending_waiver_claims} />
          <SnapshotAlert icon={<Bell size={16} />} label="Unread" value={overview.unread_notifications} />
        </div>
      </div>
      <div className="surface overflow-hidden">
        <div className="flex items-center justify-between border-b border-neutral-100 px-5 py-4"><div><p className="text-xs font-black uppercase text-red-700">Standings</p><h2 className="mt-1 text-xl font-black">Top Teams</h2></div><Link href={`/leagues/${league.id}/standings`} className="text-sm font-black text-red-700">Full Table</Link></div>
        {hasRecordedResults ? <div className="divide-y divide-neutral-100">{overview.standings.slice(0, 5).map((standing) => <div key={standing.team_id} className="grid grid-cols-[32px_1fr_auto] gap-3 px-5 py-3"><p className="font-black text-red-700">{standing.rank}</p><p className="truncate font-black">{standing.team_name}</p><p className="font-black">{standing.wins}-{standing.losses}-{standing.ties}</p></div>)}</div> : <div className="p-5"><EmptyState message="Standings begin after Week 1 results are finalized." /></div>}
      </div>
      {overview.recent_activity.length > 0 && <div className="surface overflow-hidden xl:col-span-2"><div className="border-b border-neutral-100 px-5 py-4"><p className="text-xs font-black uppercase text-red-700">League Activity</p><h2 className="mt-1 text-xl font-black">Recent Moves</h2></div><div className="divide-y divide-neutral-100">{overview.recent_activity.slice(0, 8).map((item) => <div key={item.id} className="grid gap-2 px-5 py-3 sm:grid-cols-[150px_1fr_auto]"><p className="text-xs font-black uppercase text-neutral-500">{formatLeagueStatus(item.transaction_type)}</p><p className="font-semibold text-neutral-800">{item.summary}</p><p className="text-xs font-semibold text-neutral-500">{new Date(item.created_at).toLocaleString()}</p></div>)}</div></div>}
    </div>
  );
}

function SnapshotAlert({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return <div className="flex items-center gap-2 border-r border-neutral-200 px-4 py-3 last:border-r-0"><span className="text-neutral-500">{icon}</span><div><p className="text-xs font-black uppercase text-neutral-500">{label}</p><p className="font-black">{value}</p></div></div>;
}

function LeagueDraftStatusPanel({
  league,
  draftState,
  error,
}: {
  league: FantasyLeague;
  draftState: LeagueDraftState | null;
  error: string;
}) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const interval = window.setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => {
      window.clearInterval(interval);
    };
  }, []);

  if (!draftState?.enter_url && !error) {
    return null;
  }

  const startsInSeconds =
    draftState?.draft_status === "scheduled" &&
    draftState.draft_scheduled_at
      ? Math.max(
          Math.ceil(
            (new Date(
              draftState.draft_scheduled_at,
            ).getTime() -
              now) /
              1000,
          ),
          0,
        )
      : null;
  const onClockLabel = formatDraftStateOnClock(
    draftState,
  );
  const draftHref =
    draftState?.draft_status === "complete" && draftState.draft_session_id
      ? `/leagues/${league.id}/draft/${draftState.draft_session_id}/summary`
      : draftState?.enter_url ?? `/leagues/${league.id}/draft`;
  const isComplete = draftState?.draft_status === "complete";

  return (
    <div className="surface overflow-hidden">
      <div className="grid gap-4 border-b border-neutral-100 px-5 py-5 lg:grid-cols-[1fr_auto] lg:items-center">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            Draft Status
          </p>
          <h2 className="mt-1 text-2xl font-black text-neutral-950">
            {isComplete ? "Draft complete" : startsInSeconds !== null ? "Draft countdown is running" : "Draft room is active"}
          </h2>
          <p className="mt-2 text-sm font-semibold leading-6 text-neutral-600">
            {error || (isComplete ? "Review every selection, final roster, and Fantasy IQ team grade." : `On clock: ${onClockLabel}. Status updates automatically.`)}
          </p>
          {league.draft_room_note && (
            <p className="mt-2 whitespace-pre-wrap text-sm font-semibold leading-6 text-neutral-700">
              {league.draft_room_note}
            </p>
          )}
        </div>

        <Link
          href={draftHref}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
        >
          <ClipboardList size={17} />
          {isComplete ? "View Draft Summary" : "Enter Draft Room"}
        </Link>
      </div>

      {draftState && (
        <div className="grid gap-4 p-5 md:grid-cols-3">
          <LeagueMetric
            label={
              startsInSeconds !== null
                ? "Starts in"
                : "Status"
            }
            value={
              startsInSeconds !== null
                ? formatClockSeconds(startsInSeconds)
                : formatLeagueStatus(
                    String(draftState.draft_status),
                  )
            }
          />
          <LeagueMetric
            label="On clock"
            value={onClockLabel}
          />
          <LeagueMetric
            label="Pick"
            value={
              draftState.current_overall_pick
                ? `Round ${draftState.current_round ?? "-"}, Pick ${draftState.current_overall_pick}`
                : "Not started"
            }
          />
        </div>
      )}
    </div>
  );
}

function formatDraftStateOnClock(
  draftState: LeagueDraftState | null,
) {
  if (!draftState) {
    return "Loading";
  }

  const teamLabel =
    draftState.current_team_name ??
    (draftState.current_draft_spot
      ? `Team ${draftState.current_draft_spot}`
      : "Not started");

  if (
    draftState.current_manager_name &&
    teamLabel !== "Not started"
  ) {
    return `${teamLabel} / ${draftState.current_manager_name}`;
  }

  return teamLabel;
}

function formatClockSeconds(seconds: number) {
  const normalizedSeconds = Math.max(
    Math.floor(seconds),
    0,
  );
  const minutes = Math.floor(normalizedSeconds / 60);
  const remainingSeconds = normalizedSeconds % 60;

  if (minutes === 0) {
    return `${remainingSeconds}s`;
  }

  return `${minutes}:${remainingSeconds.toString().padStart(2, "0")}`;
}

function LeagueMembersPanel({
  league,
}: {
  league: FantasyLeague;
}) {
  const [members, setMembers] = useState<
    LeagueMember[]
  >([]);
  const [email, setEmail] = useState("");
  const [invite, setInvite] =
    useState<LeagueInvitationResponse | null>(null);
  const [isLoading, setIsLoading] =
    useState(true);
  const [isInviting, setIsInviting] =
    useState(false);
  const [error, setError] = useState("");
  const [inviteError, setInviteError] =
    useState("");
  const [copiedInviteUrl, setCopiedInviteUrl] =
    useState(false);
  const [removingUserId, setRemovingUserId] =
    useState<string | null>(null);
  const isCommissioner =
    league.current_user_role === "commissioner";

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setIsLoading(true);
      setError("");

      void listLeagueMembers(
        league.id,
        controller.signal,
      )
        .then(setMembers)
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) {
            return;
          }

          console.error(requestError);
          setError(
            getReadableErrorMessage(
              requestError,
              "League members could not be loaded.",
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
  }, [league.id]);

  async function submitInvite(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    void createInvite({
      sendEmail: true,
    });
  }

  async function createInvite({
    sendEmail,
  }: {
    sendEmail: boolean;
  }) {
    if (!email.trim()) {
      setInviteError("Email is required.");
      return;
    }

    setIsInviting(true);
    setInviteError("");
    setInvite(null);

    try {
      const nextInvite =
        await createLeagueInvitation(league.id, {
          email: email.trim(),
          send_email: sendEmail,
        });
      setInvite(nextInvite);
      setCopiedInviteUrl(false);
      setEmail("");
    } catch (requestError) {
      console.error(requestError);
      setInviteError(
        getReadableErrorMessage(
          requestError,
          "Invitation could not be created.",
        ),
      );
    } finally {
      setIsInviting(false);
    }
  }

  const inviteUrl =
    invite?.invite_url ??
    (invite?.token && typeof window !== "undefined"
      ? `${window.location.origin}/join/${invite.token}`
      : "");

  async function copyInviteUrl() {
    if (!inviteUrl) {
      return;
    }

    await navigator.clipboard.writeText(inviteUrl);
    setCopiedInviteUrl(true);
  }

  async function removeMember(member: LeagueMember) {
    if (!member.user_id || member.role === "commissioner") return;
    if (!window.confirm(`Remove ${member.display_name} and their team from this league?`)) {
      return;
    }

    setRemovingUserId(member.user_id);
    setError("");
    try {
      await removeLeagueMember(league.id, member.user_id);
      setMembers((current) =>
        current.filter((item) => item.user_id !== member.user_id),
      );
    } catch (requestError) {
      setError(
        getReadableErrorMessage(requestError, "The league member could not be removed."),
      );
    } finally {
      setRemovingUserId(null);
    }
  }

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          Members & Teams
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          Joined {members.length} / League size {league.team_count}
        </h2>
      </div>

      {error && (
        <div className="m-5 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5"
          />
          <p>{error}</p>
        </div>
      )}

      {isLoading ? (
        <div className="flex min-h-32 items-center justify-center">
          <LoaderCircle
            className="animate-spin text-neutral-500"
            size={24}
          />
        </div>
      ) : members.length === 0 ? (
        <div className="p-5">
          <EmptyState message="No active members are visible for this league." />
        </div>
      ) : (
        <div className="divide-y divide-neutral-100">
          {members.map((member) => (
            <div
              key={member.user_id ?? `team-${member.team_id}`}
              className="grid gap-3 px-5 py-4 md:grid-cols-[1fr_140px_1fr_44px] md:items-center"
            >
              <div>
                <p className="font-black text-neutral-950">
                  {member.display_name}
                </p>
                <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                  {member.email ?? "Email hidden"}
                </p>
              </div>
              <p className="font-black text-neutral-800">
                {formatLeagueStatus(member.role)}
              </p>
              <p className="font-semibold text-neutral-700">
                {member.team_name
                  ? `${member.team_name}${
                      member.draft_position
                        ? ` / Spot ${member.draft_position}`
                        : ""
                    }`
                  : "No team assigned yet"}
              </p>
              <div className="flex size-11 items-center justify-center">
                {isCommissioner && member.user_id && member.role !== "commissioner" && (
                  <button
                    type="button"
                    title={`Remove ${member.display_name}`}
                    aria-label={`Remove ${member.display_name} from league`}
                    disabled={removingUserId === member.user_id}
                    onClick={() => void removeMember(member)}
                    className="inline-flex size-10 items-center justify-center rounded-lg border border-red-200 bg-white text-red-700 transition hover:bg-red-50 disabled:text-neutral-400"
                  >
                    {removingUserId === member.user_id ? (
                      <LoaderCircle size={17} className="animate-spin" />
                    ) : (
                      <Trash2 size={17} />
                    )}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {isCommissioner && (
        <form
          onSubmit={submitInvite}
          className="border-t border-neutral-100 p-5"
        >
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-neutral-900 p-2 text-white">
              <MailPlus size={18} />
            </div>
            <div>
              <h3 className="font-black text-neutral-950">
                Invite Member
              </h3>
              <p className="text-sm font-semibold text-neutral-500">
                Send through Supabase or create a link only when email limits
                are blocking delivery.
              </p>
            </div>
          </div>

          <div className="mt-4 grid gap-3 lg:grid-cols-[1fr_auto_auto]">
            <input
              type="email"
              value={email}
              onChange={(event) =>
                setEmail(event.target.value)
              }
              placeholder="member@example.com"
              className="field-control px-4 py-3 font-semibold"
            />
            <button
              type="submit"
              disabled={isInviting}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400"
            >
              {isInviting ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <MailPlus size={17} />
              )}
              Send Email
            </button>
            <button
              type="button"
              disabled={isInviting}
              onClick={() =>
                void createInvite({
                  sendEmail: false,
                })
              }
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100 disabled:bg-neutral-100 disabled:text-neutral-400"
            >
              {isInviting ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <Copy size={17} />
              )}
              Create Link Only
            </button>
          </div>

          {inviteError && (
            <p className="mt-3 font-semibold text-red-700">
              {inviteError}
            </p>
          )}

          {inviteUrl && invite && (
            <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <p className="text-xs font-black uppercase tracking-wider text-red-700">
                    Invite ready
                  </p>
                  <p className="mt-1 text-sm font-semibold text-neutral-700">
                    Email status:{" "}
                    <span className="font-black">
                      {formatInviteDeliveryStatus(
                        invite.email_delivery_status,
                      )}
                    </span>
                  </p>
                  {invite.email_delivery_detail && (
                    <p className="mt-1 text-xs font-semibold leading-5 text-red-700">
                      {invite.email_delivery_detail}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={copyInviteUrl}
                  className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-red-200 bg-white px-4 py-2 text-xs font-black uppercase tracking-wide text-red-700 transition hover:bg-red-100"
                >
                  <Copy size={15} />
                  {copiedInviteUrl ? "Copied" : "Copy Link"}
                </button>
              </div>
              <p className="mt-3 break-all rounded-lg bg-white px-3 py-3 text-sm font-semibold text-neutral-900">
                {inviteUrl}
              </p>
            </div>
          )}
        </form>
      )}
    </div>
  );
}

function CommissionerRequestsPanel({
  league,
}: {
  league: FantasyLeague;
}) {
  const [requests, setRequests] = useState<
    LeagueCommissionerRequest[]
  >([]);
  const [requestType, setRequestType] =
    useState<LeagueCommissionerRequestType>("draft");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] =
    useState(true);
  const [isSubmitting, setIsSubmitting] =
    useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const isCommissioner =
    league.current_user_role === "commissioner";

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void refreshRequests(controller.signal);
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [league.id]);

  async function refreshRequests(
    signal?: AbortSignal,
  ) {
    setIsLoading(true);
    setError("");

    try {
      const nextRequests =
        await listLeagueCommissionerRequests(
          league.id,
          signal,
        );
      setRequests(nextRequests);
    } catch (requestError) {
      if (isAbortError(requestError)) {
        return;
      }

      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "Requests could not be loaded.",
        ),
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function submitRequest(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!title.trim() || !message.trim()) {
      setError("Title and details are required.");
      return;
    }

    setIsSubmitting(true);
    setError("");
    setNotice("");

    try {
      await createLeagueCommissionerRequest(league.id, {
        request_type: requestType,
        title: title.trim(),
        message: message.trim(),
      });
      setTitle("");
      setMessage("");
      setNotice("Request sent.");
      await refreshRequests();
    } catch (requestError) {
      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "Request could not be sent.",
        ),
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  async function resolveRequest(
    requestId: number,
    status: LeagueCommissionerRequestStatus,
  ) {
    setError("");
    setNotice("");

    try {
      await updateLeagueCommissionerRequest(
        league.id,
        requestId,
        {
          status,
          commissioner_response:
            status === "approved"
              ? "Approved by commissioner."
              : status === "declined"
                ? "Declined by commissioner."
                : "Closed by commissioner.",
        },
      );
      setNotice("Request updated.");
      await refreshRequests();
    } catch (requestError) {
      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "Request could not be updated.",
        ),
      );
    }
  }

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          Commissioner Requests
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          {isCommissioner
            ? "Member Request Queue"
            : "Ask The Commissioner"}
        </h2>
      </div>

      {(error || notice) && (
        <div className="space-y-3 px-5 pt-5">
          {error && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 font-semibold text-red-700">
              {error}
            </p>
          )}
          {notice && (
            <p className="rounded-lg border border-green-200 bg-green-50 px-4 py-3 font-semibold text-green-700">
              {notice}
            </p>
          )}
        </div>
      )}

      {!isCommissioner && (
        <form
          onSubmit={submitRequest}
          className="grid gap-3 border-b border-neutral-100 p-5 lg:grid-cols-[180px_1fr]"
        >
          <select
            value={requestType}
            onChange={(event) =>
              setRequestType(
                event.target.value as LeagueCommissionerRequestType,
              )
            }
            className="field-control px-4 py-3 font-semibold"
          >
            <option value="draft">Draft</option>
            <option value="settings">Settings</option>
            <option value="roster">Roster</option>
            <option value="waiver">Waiver</option>
            <option value="trade">Trade</option>
            <option value="other">Other</option>
          </select>
          <input
            value={title}
            onChange={(event) =>
              setTitle(event.target.value)
            }
            placeholder="Short request title"
            className="field-control px-4 py-3 font-semibold"
          />
          <textarea
            value={message}
            onChange={(event) =>
              setMessage(event.target.value)
            }
            placeholder="Explain what you need changed or reviewed."
            rows={4}
            className="field-control px-4 py-3 font-semibold lg:col-span-2"
          />
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400 lg:col-span-2 lg:w-fit"
          >
            {isSubmitting ? (
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
            ) : (
              <MessageSquarePlus size={17} />
            )}
            Send Request
          </button>
        </form>
      )}

      {isLoading ? (
        <div className="flex min-h-28 items-center justify-center">
          <LoaderCircle
            className="animate-spin text-neutral-500"
            size={24}
          />
        </div>
      ) : requests.length === 0 ? (
        <div className="p-5">
          <EmptyState message="No commissioner requests yet." />
        </div>
      ) : (
        <div className="divide-y divide-neutral-100">
          {requests.map((request) => (
            <div
              key={request.id}
              className="grid gap-4 px-5 py-4 lg:grid-cols-[1fr_auto]"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-black text-neutral-950">
                    {request.title}
                  </p>
                  <span className="rounded-md bg-neutral-100 px-2 py-1 text-xs font-black uppercase tracking-wide text-neutral-600">
                    {formatLeagueStatus(request.request_type)}
                  </span>
                  <span className="rounded-md bg-red-50 px-2 py-1 text-xs font-black uppercase tracking-wide text-red-700">
                    {formatLeagueStatus(request.status)}
                  </span>
                </div>
                <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                  {request.display_name ?? "League member"}
                </p>
                <p className="mt-2 whitespace-pre-wrap text-sm font-semibold leading-6 text-neutral-700">
                  {request.message}
                </p>
                {request.commissioner_response && (
                  <p className="mt-2 rounded-lg bg-neutral-50 px-3 py-2 text-sm font-semibold text-neutral-800">
                    {request.commissioner_response}
                  </p>
                )}
              </div>

              {isCommissioner && request.status === "open" && (
                <div className="flex flex-wrap items-start gap-2">
                  <RequestAction
                    label="Approve"
                    onClick={() =>
                      void resolveRequest(
                        request.id,
                        "approved",
                      )
                    }
                  />
                  <RequestAction
                    label="Decline"
                    onClick={() =>
                      void resolveRequest(
                        request.id,
                        "declined",
                      )
                    }
                  />
                  <RequestAction
                    label="Close"
                    onClick={() =>
                      void resolveRequest(
                        request.id,
                        "closed",
                      )
                    }
                  />
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RequestAction({
  label,
  onClick,
}: {
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
    >
      {label}
    </button>
  );
}

function formatInviteDeliveryStatus(
  status: string,
) {
  if (status === "sent") {
    return "Email sent";
  }

  if (status === "rate_limited") {
    return "Email rate limited";
  }

  if (status === "not_attempted") {
    return "Link only";
  }

  if (status === "not_configured") {
    return "Email not configured";
  }

  if (status === "failed") {
    return "Email failed";
  }

  return formatLeagueStatus(status);
}
