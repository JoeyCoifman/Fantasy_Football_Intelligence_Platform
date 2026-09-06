"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertCircle, LoaderCircle, Save, Trash2 } from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import { FantasyTeamMark } from "@/components/league/fantasy-team-mark";
import PlayerAvatar from "@/components/player-avatar";
import { EmptyState } from "@/components/platform-ui";
import {
  fetchMyLeagueTeam,
  fetchFantasyTeam,
  getLeagueLineup,
  getLeagueOverview,
  listFantasyTeams,
  saveLeagueLineup,
  transactLeagueRoster,
} from "@/lib/fantasy-team-api";
import { getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { FantasyLeague, FantasyTeamDetailResponse, FantasyTeamResponse } from "@/types/fantasy-team";
import type { LeagueLineup, LeagueOverview } from "@/types/league-season";

export default function LeagueTeamPage() {
  return <LeagueDataPage>{(league) => <TeamExperience league={league} />}</LeagueDataPage>;
}

function TeamExperience({ league }: { league: FantasyLeague }) {
  const [detail, setDetail] = useState<FantasyTeamDetailResponse | null>(null);
  const [viewedDetail, setViewedDetail] = useState<FantasyTeamDetailResponse | null>(null);
  const [teams, setTeams] = useState<FantasyTeamResponse[]>([]);
  const [selectedTeamId, setSelectedTeamId] = useState(0);
  const [overview, setOverview] = useState<LeagueOverview | null>(null);
  const [lineup, setLineup] = useState<LeagueLineup | null>(null);
  const [assignments, setAssignments] = useState<Record<string, string>>({});
  const [week, setWeek] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (signal?: AbortSignal, selectedWeek?: number) => {
    try {
      const [teamDetail, nextOverview, nextTeams] = await Promise.all([
        fetchMyLeagueTeam(league.id, signal),
        getLeagueOverview(league.id, signal),
        listFantasyTeams({ leagueId: league.id }, signal),
      ]);
      const targetWeek = selectedWeek ?? nextOverview.current_week;
      const nextLineup = await getLeagueLineup(league.id, targetWeek, signal);
      setDetail(teamDetail);
      setViewedDetail(teamDetail);
      setTeams(nextTeams);
      setSelectedTeamId((current) => current || teamDetail.team.id);
      setOverview(nextOverview);
      setWeek(targetWeek);
      setLineup(nextLineup);
      setAssignments(Object.fromEntries(nextLineup.players.map((player) => [player.player_id, player.slot])));
      setError("");
    } catch (requestError) {
      if (!isAbortError(requestError)) {
        setError(getReadableErrorMessage(requestError, "Team data could not be loaded."));
      }
    } finally {
      if (!signal?.aborted) setIsLoading(false);
    }
  }, [league.id]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => void load(controller.signal), 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [load]);

  const slots = useMemo(() => buildLineupSlots(league), [league]);
  const displayedTeam = viewedDetail ?? detail;
  const isMyTeam = displayedTeam?.team.id === detail?.team.id;
  const record = overview?.standings.find((row) => row.team_id === displayedTeam?.team.id);

  async function changeTeam(teamId: number) {
    setSelectedTeamId(teamId);
    setError("");
    setNotice("");
    if (teamId === detail?.team.id) {
      setViewedDetail(detail);
      return;
    }
    setIsLoading(true);
    try {
      setViewedDetail(await fetchFantasyTeam(teamId));
    } catch (requestError) {
      setError(getReadableErrorMessage(requestError, "Team roster could not be loaded."));
    } finally {
      setIsLoading(false);
    }
  }

  async function changeWeek(nextWeek: number) {
    setIsLoading(true);
    setWeek(nextWeek);
    await load(undefined, nextWeek);
  }

  async function save() {
    if (!lineup) return;
    setIsSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await saveLeagueLineup(
        league.id,
        week,
        lineup.players.map((player) => ({
          player_id: player.player_id,
          slot: assignments[player.player_id],
        })),
      );
      setLineup(saved);
      setNotice("Lineup saved.");
    } catch (requestError) {
      setError(getReadableErrorMessage(requestError, "Lineup could not be saved."));
    } finally {
      setIsSaving(false);
    }
  }

  async function dropPlayer(playerId: string) {
    setIsSaving(true);
    setError("");
    setNotice("");
    try {
      await transactLeagueRoster(league.id, { drop_player_id: playerId });
      setNotice("Player dropped. The roster and player pool are updated.");
      await load(undefined, week);
    } catch (requestError) {
      setError(getReadableErrorMessage(requestError, "Player could not be dropped."));
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading && !lineup) {
    return <div className="surface flex min-h-48 items-center justify-center"><LoaderCircle className="animate-spin" size={24} /></div>;
  }

  if (!detail || !lineup || !displayedTeam) {
    return <EmptyState message={error || "No team is assigned to your user in this league."} />;
  }

  const lineupStarters = lineup.players.filter((player) => player.is_starter);
  const lineupBench = lineup.players.filter((player) => !player.is_starter);
  const rosterStarters = displayedTeam.roster.filter((player) => player.is_starter);
  const rosterBench = displayedTeam.roster.filter((player) => !player.is_starter);

  return (
    <div className="space-y-6">
      <div className="surface overflow-hidden">
        <div className="grid gap-4 border-b border-neutral-100 bg-neutral-950 px-5 py-6 text-white md:grid-cols-[1fr_auto] md:items-center">
          <div className="flex items-start gap-3">
            <FantasyTeamMark name={displayedTeam.team.name} favoriteTeam={displayedTeam.team.favorite_nfl_team} size="lg" />
            <div>
              <p className="text-xs font-black uppercase text-red-300">{isMyTeam ? "My Team" : "League Team"}</p>
              <h2 className="mt-1 text-3xl font-black text-white">{displayedTeam.team.name}</h2>
              <p className="mt-1 text-sm font-semibold text-neutral-300">
                {displayedTeam.team.owner_name ?? "Manager not assigned"} / {" "}
                {record ? `${record.wins}-${record.losses}-${record.ties} / ${record.points_for.toFixed(2)} PF` : `${displayedTeam.total_players} rostered`}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs font-black uppercase text-neutral-300" htmlFor="team-view">View team</label>
            <select id="team-view" value={selectedTeamId} onChange={(event) => void changeTeam(Number(event.target.value))} className="field-control min-w-44 bg-white px-3 py-2 font-black text-neutral-950">
              {teams.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
            </select>
            {isMyTeam && <>
            <label className="text-xs font-black uppercase text-neutral-300" htmlFor="lineup-week">Week</label>
            <select id="lineup-week" value={week} onChange={(event) => void changeWeek(Number(event.target.value))} className="field-control bg-white px-3 py-2 font-black text-neutral-950">
              {Array.from({ length: 18 }, (_, index) => index + 1).map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <button type="button" onClick={() => void save()} disabled={isSaving || lineup.is_final} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-red-700 px-4 py-2 text-sm font-black text-white disabled:bg-neutral-400">
              {isSaving ? <LoaderCircle className="animate-spin" size={16} /> : <Save size={16} />} Save Lineup
            </button>
            </>}
          </div>
        </div>

        {(error || notice) && <div className="px-5 pt-4">
          <p className={`flex items-center gap-2 rounded-lg border px-4 py-3 font-semibold ${error ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>
            {error && <AlertCircle size={17} />}{error || notice}
          </p>
        </div>}

        {(isMyTeam ? lineup.players.length : displayedTeam.roster.length) === 0 ? <div className="p-5"><EmptyState message="Drafted and acquired players will appear here immediately." /></div> : isMyTeam ? <div className="space-y-6 p-5">
          <RosterSection title="Starting lineup" detail={`${lineupStarters.length} active scoring slots`} tone="starter">
            {lineupStarters.map((player) => <EditablePlayerCard key={player.player_id} player={player} slots={slots} assignment={assignments[player.player_id] ?? player.slot} lineupFinal={lineup.is_final} isSaving={isSaving} onAssignment={(slot) => setAssignments((current) => ({ ...current, [player.player_id]: slot }))} onDrop={() => void dropPlayer(player.player_id)} />)}
          </RosterSection>
          <RosterSection title="Bench and reserve" detail={`${lineupBench.length} non-scoring roster spots`} tone="bench">
            {lineupBench.map((player) => <EditablePlayerCard key={player.player_id} player={player} slots={slots} assignment={assignments[player.player_id] ?? player.slot} lineupFinal={lineup.is_final} isSaving={isSaving} onAssignment={(slot) => setAssignments((current) => ({ ...current, [player.player_id]: slot }))} onDrop={() => void dropPlayer(player.player_id)} />)}
          </RosterSection>
        </div> : <div className="space-y-6 p-5">
          <RosterSection title="Starting lineup" detail={`${rosterStarters.length} starters`} tone="starter">
            {rosterStarters.map((player) => <ReadOnlyPlayerCard key={player.player_id} player={player} />)}
          </RosterSection>
          <RosterSection title="Bench and reserve" detail={`${rosterBench.length} reserves`} tone="bench">
            {rosterBench.map((player) => <ReadOnlyPlayerCard key={player.player_id} player={player} />)}
          </RosterSection>
        </div>}
        <div className="grid gap-3 border-t border-neutral-100 bg-neutral-50 p-5 sm:grid-cols-3">
          {isMyTeam ? <><Metric label="Week" value={String(week)} /><Metric label="Starter score" value={lineup.starter_points.toFixed(2)} /><Metric label="Lineup status" value={lineup.is_final ? "Final" : "Open"} /></> : <><Metric label="Players" value={String(displayedTeam.total_players)} /><Metric label="Starters" value={String(displayedTeam.starter_count)} /><Metric label="Bench" value={String(displayedTeam.bench_count)} /></>}
        </div>
      </div>
    </div>
  );
}

function buildLineupSlots(league: FantasyLeague) {
  const slots: string[] = [];
  const settings: Array<[string, number]> = [
    ["QB", league.qb_slots], ["RB", league.rb_slots], ["WR", league.wr_slots],
    ["TE", league.te_slots], ["FLEX", league.flex_slots], ["SUPERFLEX", league.superflex_slots],
    ["DST", league.dst_slots], ["K", 1], ["BENCH", league.bench_slots], ["IR", league.ir_slots],
  ];
  settings.forEach(([name, count]) => {
    for (let index = 1; index <= count; index += 1) slots.push(`${name}${index}`);
  });
  return slots;
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div><p className="text-xs font-black uppercase text-neutral-500">{label}</p><p className="mt-1 font-black text-neutral-950">{value}</p></div>;
}

function RosterSection({ title, detail, tone, children }: { title: string; detail: string; tone: "starter" | "bench"; children: React.ReactNode }) {
  return <section className={`overflow-hidden rounded-lg border ${tone === "starter" ? "border-red-200" : "border-neutral-300"}`}><div className={`flex items-center justify-between gap-3 px-4 py-3 ${tone === "starter" ? "bg-red-700 text-white" : "bg-neutral-800 text-white"}`}><h3 className="text-sm font-black uppercase">{title}</h3><p className="text-xs font-bold text-white/75">{detail}</p></div><div className="grid gap-3 bg-neutral-50 p-3 lg:grid-cols-2">{children}</div></section>;
}

function EditablePlayerCard({ player, slots, assignment, lineupFinal, isSaving, onAssignment, onDrop }: { player: LeagueLineup["players"][number]; slots: string[]; assignment: string; lineupFinal: boolean; isSaving: boolean; onAssignment: (slot: string) => void; onDrop: () => void }) {
  return <div className="grid min-h-24 gap-3 rounded-lg border border-neutral-200 bg-white p-3 shadow-sm sm:grid-cols-[44px_minmax(0,1fr)_120px_44px] sm:items-center"><Link href={`/players/${encodeURIComponent(player.player_id)}`}><PlayerAvatar name={player.display_name} headshot={player.headshot} size="sm" /></Link><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><Link href={`/players/${encodeURIComponent(player.player_id)}`} className="truncate font-black text-neutral-950 hover:text-red-700">{player.display_name}</Link><span className="rounded bg-neutral-100 px-2 py-1 text-xs font-black text-neutral-600">{player.fantasy_points.toFixed(2)}</span></div><p className="mt-1 text-xs font-bold uppercase text-neutral-500">{player.position ?? "NFL"} / {player.nfl_team ?? "FA"}{player.is_locked ? " / Locked" : ""}</p></div><select aria-label={`${player.display_name} lineup slot`} value={assignment} disabled={player.is_locked || lineupFinal} onChange={(event) => onAssignment(event.target.value)} className="field-control min-w-0 px-3 py-2 font-black">{slots.map((slot) => <option key={slot} value={slot}>{slot}</option>)}</select><button type="button" title="Drop player" aria-label={`Drop ${player.display_name}`} disabled={isSaving} onClick={onDrop} className="inline-flex size-10 items-center justify-center rounded-lg border border-red-200 text-red-700 hover:bg-red-50 disabled:text-neutral-300"><Trash2 size={17} /></button></div>;
}

function ReadOnlyPlayerCard({ player }: { player: FantasyTeamDetailResponse["roster"][number] }) {
  const name = player.display_name ?? player.player_id;
  return <Link href={`/players/${encodeURIComponent(player.player_id)}`} className="flex min-h-24 items-center gap-3 rounded-lg border border-neutral-200 bg-white p-3 shadow-sm transition hover:border-red-200 hover:ring-2 hover:ring-red-100"><PlayerAvatar name={name} headshot={player.headshot} size="sm" /><div className="min-w-0"><p className="truncate font-black text-neutral-950">{name}</p><p className="mt-1 text-xs font-bold uppercase text-neutral-500">{player.position ?? "NFL"} / {player.latest_team ?? "FA"}</p><span className="mt-2 inline-flex rounded bg-neutral-100 px-2 py-1 text-xs font-black uppercase text-neutral-600">{player.roster_slot}</span></div></Link>;
}
