"use client";

import { useCallback, useEffect, useState } from "react";
import { CalendarPlus, CheckCircle2, LoaderCircle, RefreshCw, Shield } from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import { EmptyState } from "@/components/platform-ui";
import {
  finalizeLeagueWeek,
  generateLeagueSchedule,
  getLeagueMatchup,
  getLeagueOverview,
  getLeagueWeekSchedule,
} from "@/lib/fantasy-team-api";
import { formatLeagueStatus, getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { FantasyLeague } from "@/types/fantasy-team";
import type { LeagueMatchup } from "@/types/league-season";

export default function LeagueMatchupPage() {
  return <LeagueDataPage>{(league) => <MatchupExperience league={league} />}</LeagueDataPage>;
}

function MatchupExperience({ league }: { league: FantasyLeague }) {
  const [matchup, setMatchup] = useState<LeagueMatchup | null>(null);
  const [weekSchedule, setWeekSchedule] = useState<LeagueMatchup[]>([]);
  const [week, setWeek] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const isCommissioner = league.current_user_role === "commissioner";

  const load = useCallback(async (signal?: AbortSignal, selectedWeek?: number) => {
    try {
      const overview = await getLeagueOverview(league.id, signal);
      const targetWeek = selectedWeek ?? overview.current_week;
      const [nextMatchup, nextSchedule] = await Promise.all([
        getLeagueMatchup(league.id, targetWeek, signal),
        getLeagueWeekSchedule(league.id, targetWeek, signal),
      ]);
      setWeek(targetWeek);
      setMatchup(nextMatchup);
      setWeekSchedule(nextSchedule);
      setError("");
    } catch (requestError) {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "Matchup could not be loaded."));
    } finally {
      if (!signal?.aborted) setIsLoading(false);
    }
  }, [league.id]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => void load(controller.signal), 0);
    const interval = window.setInterval(() => void load(controller.signal, week), 15000);
    return () => { window.clearTimeout(timer); window.clearInterval(interval); controller.abort(); };
  }, [load, week]);

  async function generate() {
    setIsWorking(true); setError(""); setNotice("");
    try {
      const result = await generateLeagueSchedule(league.id);
      setNotice(result.matchups_created ? `${result.matchups_created} matchups generated.` : "The persisted schedule is already current.");
      await load(undefined, week);
    } catch (requestError) {
      setError(getReadableErrorMessage(requestError, "Schedule could not be generated."));
    } finally { setIsWorking(false); }
  }

  async function finalize() {
    setIsWorking(true); setError(""); setNotice("");
    try {
      const result = await finalizeLeagueWeek(league.id, week);
      setNotice(`${result.finalized_matchups} matchup${result.finalized_matchups === 1 ? "" : "s"} finalized.`);
      await load(undefined, week);
    } catch (requestError) {
      setError(getReadableErrorMessage(requestError, "Week could not be finalized."));
    } finally { setIsWorking(false); }
  }

  return (
    <div className="space-y-6">
      <div className="surface overflow-hidden">
        <div className="flex flex-col gap-4 border-b border-neutral-100 px-5 py-5 md:flex-row md:items-center md:justify-between">
          <div className="flex items-start gap-3">
            <div className="rounded-lg bg-neutral-900 p-2 text-white"><Shield size={20} /></div>
            <div><p className="text-xs font-black uppercase text-red-700">Weekly Matchup</p><h2 className="mt-1 text-2xl font-black text-neutral-950">Week {week}</h2></div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="Matchup week" value={week} onChange={(event) => { setIsLoading(true); void load(undefined, Number(event.target.value)); }} className="field-control px-3 py-2 font-black">
              {Array.from({ length: 18 }, (_, index) => index + 1).map((item) => <option key={item} value={item}>Week {item}</option>)}
            </select>
            <button type="button" title="Refresh scoring" onClick={() => void load(undefined, week)} className="inline-flex size-10 items-center justify-center rounded-lg border border-neutral-300"><RefreshCw size={17} /></button>
            {isCommissioner && !matchup && <button type="button" onClick={() => void generate()} disabled={isWorking} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-neutral-900 px-4 py-2 text-sm font-black text-white"><CalendarPlus size={17} /> Generate Schedule</button>}
            {isCommissioner && matchup && matchup.status !== "final" && <button type="button" onClick={() => void finalize()} disabled={isWorking} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-red-700 px-4 py-2 text-sm font-black text-white"><CheckCircle2 size={17} /> Finalize Week</button>}
          </div>
        </div>
        {(error || notice) && <p className={`m-5 rounded-lg border px-4 py-3 font-semibold ${error ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{error || notice}</p>}
        {isLoading ? <div className="flex min-h-48 items-center justify-center"><LoaderCircle className="animate-spin" size={24} /></div> : !matchup ? <div className="p-5"><EmptyState message={weekSchedule.length ? "Your team does not have a matchup this week. The full league schedule is shown below." : "No matchup exists for this week. The commissioner can generate the persisted season schedule once every league team is assigned."} /></div> : (
          <>
            <div className="grid border-b border-neutral-100 md:grid-cols-[1fr_auto_1fr]">
              <TeamScore team={matchup.team_a} winner={matchup.winner_team_id === matchup.team_a.team_id} />
              <div className="flex items-center justify-center border-y border-neutral-100 px-5 py-4 text-sm font-black uppercase text-neutral-500 md:border-x md:border-y-0">{formatLeagueStatus(matchup.status)}</div>
              <TeamScore team={matchup.team_b} winner={matchup.winner_team_id === matchup.team_b.team_id} align="right" />
            </div>
            <div className="grid md:grid-cols-2">
              <LineupTable team={matchup.team_a} />
              <div className="border-t border-neutral-100 md:border-l md:border-t-0"><LineupTable team={matchup.team_b} /></div>
            </div>
          </>
        )}
      </div>
      {weekSchedule.length > 0 && <div className="surface overflow-hidden"><div className="border-b border-neutral-100 px-5 py-5"><p className="text-xs font-black uppercase text-red-700">Generated schedule</p><h2 className="mt-1 text-2xl font-black text-neutral-950">All Week {week} Matchups</h2></div><div className="grid gap-3 p-5 md:grid-cols-2">{weekSchedule.map((scheduledMatchup) => <div key={scheduledMatchup.id} className="rounded-lg border border-neutral-200 bg-white p-4 shadow-sm"><div className="flex items-center justify-between gap-3"><p className="text-xs font-black uppercase text-neutral-500">Matchup {scheduledMatchup.id}</p><span className="rounded bg-neutral-100 px-2 py-1 text-xs font-black uppercase text-neutral-600">{formatLeagueStatus(scheduledMatchup.status)}</span></div><div className="mt-4 grid grid-cols-[1fr_auto_1fr] items-center gap-3"><div><p className="font-black text-neutral-950">{scheduledMatchup.team_a.team_name}</p><p className="mt-1 text-xs font-semibold text-neutral-500">{scheduledMatchup.team_a.manager_name ?? "Manager not assigned"}</p></div><p className="text-xs font-black uppercase text-neutral-400">vs</p><div className="text-right"><p className="font-black text-neutral-950">{scheduledMatchup.team_b.team_name}</p><p className="mt-1 text-xs font-semibold text-neutral-500">{scheduledMatchup.team_b.manager_name ?? "Manager not assigned"}</p></div></div></div>)}</div></div>}
    </div>
  );
}

function TeamScore({ team, winner, align = "left" }: { team: LeagueMatchup["team_a"]; winner: boolean; align?: "left" | "right" }) {
  return <div className={`px-5 py-6 ${align === "right" ? "md:text-right" : ""}`}><p className="text-sm font-black text-neutral-500">{team.manager_name ?? "League manager"}</p><h3 className="mt-1 text-xl font-black text-neutral-950">{team.team_name}</h3><p className={`mt-3 text-4xl font-black ${winner ? "text-red-700" : "text-neutral-950"}`}>{team.score.toFixed(2)}</p>{winner && <p className="mt-1 text-xs font-black uppercase text-red-700">Winner</p>}</div>;
}

function LineupTable({ team }: { team: LeagueMatchup["team_a"] }) {
  return <div><div className="bg-neutral-50 px-5 py-3 text-xs font-black uppercase text-neutral-500">{team.team_name} starters</div><div className="divide-y divide-neutral-100">{team.lineup.length ? team.lineup.map((player) => <div key={player.player_id} className="grid grid-cols-[60px_1fr_auto] gap-3 px-5 py-3"><p className="font-black text-red-700">{player.slot}</p><div className="min-w-0"><p className="truncate font-black text-neutral-950">{player.display_name}</p><p className="text-xs font-bold text-neutral-500">{player.position ?? "NFL"} / {player.nfl_team ?? "FA"}</p></div><p className="font-black">{player.fantasy_points.toFixed(2)}</p></div>) : <p className="px-5 py-6 text-sm font-semibold text-neutral-500">No starters have been assigned.</p>}</div></div>;
}
