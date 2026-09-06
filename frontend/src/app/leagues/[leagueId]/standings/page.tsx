"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, Trophy } from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import { EmptyState } from "@/components/platform-ui";
import { getLeaguePlayoffs, getLeagueStandings } from "@/lib/fantasy-team-api";
import { formatLeagueStatus, getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { FantasyLeague } from "@/types/fantasy-team";
import type { LeagueStanding, PlayoffState } from "@/types/league-season";

export default function LeagueStandingsPage() {
  return <LeagueDataPage>{(league) => <StandingsExperience league={league} />}</LeagueDataPage>;
}

function StandingsExperience({ league }: { league: FantasyLeague }) {
  const [rows, setRows] = useState<LeagueStanding[]>([]);
  const [playoffs, setPlayoffs] = useState<PlayoffState | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([
      getLeagueStandings(league.id, controller.signal),
      getLeaguePlayoffs(league.id, controller.signal),
    ]).then(([nextRows, nextPlayoffs]) => {
      setRows(nextRows); setPlayoffs(nextPlayoffs); setError("");
    }).catch((requestError) => {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "Standings could not be loaded."));
    }).finally(() => { if (!controller.signal.aborted) setIsLoading(false); });
    return () => controller.abort();
  }, [league.id]);

  if (isLoading) return <div className="surface flex min-h-48 items-center justify-center"><LoaderCircle className="animate-spin" size={24} /></div>;

  const hasRecordedResults = rows.some((row) => row.wins || row.losses || row.ties || row.points_for || row.points_against);

  return <div className="space-y-6">
    <div className="surface overflow-hidden">
      <div className="flex items-start gap-3 border-b border-neutral-100 px-5 py-5"><div className="rounded-lg bg-neutral-900 p-2 text-white"><Trophy size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">Standings</p><h2 className="mt-1 text-2xl font-black text-neutral-950">{league.name}</h2><p className="mt-1 text-sm font-semibold text-neutral-500">Win percentage, then points for, then points against.</p></div></div>
      {error ? <p className="m-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 font-semibold text-red-700">{error}</p> : !hasRecordedResults ? <div className="p-5"><EmptyState message="Standings will appear after the first matchup results are finalized." /></div> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left"><thead className="bg-neutral-50 text-xs font-black uppercase text-neutral-500"><tr>{["Rank", "Team", "Manager", "W", "L", "T", "PF", "PA", "Win %", league.use_faab ? "FAAB" : "Waiver"].map((label) => <th key={label} className="px-4 py-3">{label}</th>)}</tr></thead><tbody className="divide-y divide-neutral-100">{rows.map((row) => <tr key={row.team_id}><td className="px-4 py-4 text-xl font-black text-red-700">{row.rank}</td><td className="px-4 py-4 font-black text-neutral-950">{row.team_name}{row.playoff_seed ? <span className="ml-2 rounded bg-red-50 px-2 py-1 text-xs text-red-700">Seed {row.playoff_seed}</span> : null}</td><td className="px-4 py-4 font-semibold text-neutral-600">{row.manager_name ?? "-"}</td><td className="px-4 py-4 font-black">{row.wins}</td><td className="px-4 py-4 font-black">{row.losses}</td><td className="px-4 py-4 font-black">{row.ties}</td><td className="px-4 py-4 font-black">{row.points_for.toFixed(2)}</td><td className="px-4 py-4 font-black">{row.points_against.toFixed(2)}</td><td className="px-4 py-4 font-black">{(row.winning_percentage * 100).toFixed(1)}%</td><td className="px-4 py-4 font-black">{league.use_faab ? `$${row.faab_remaining}` : `#${row.waiver_priority}`}</td></tr>)}</tbody></table></div>}
    </div>
    {playoffs && (playoffs.seeded_at || playoffs.matchups.length > 0) && <div className="surface overflow-hidden"><div className="border-b border-neutral-100 px-5 py-5"><p className="text-xs font-black uppercase text-red-700">Playoffs</p><h2 className="mt-1 text-2xl font-black text-neutral-950">{playoffs.champion_team_id ? "Season Champion" : "Bracket"}</h2></div><div className="grid gap-4 p-5 md:grid-cols-2 xl:grid-cols-3">{playoffs.matchups.map((matchup) => <div key={matchup.id} className="rounded-lg border border-neutral-200 p-4"><div className="flex justify-between text-xs font-black uppercase text-neutral-500"><span>Week {matchup.week}</span><span>{formatLeagueStatus(matchup.playoff_round ?? matchup.status)}</span></div><div className="mt-4 space-y-3"><BracketTeam name={matchup.team_a.team_name} score={matchup.team_a.score} winner={matchup.winner_team_id === matchup.team_a.team_id} /><BracketTeam name={matchup.team_b.team_name} score={matchup.team_b.score} winner={matchup.winner_team_id === matchup.team_b.team_id} /></div></div>)}</div></div>}
  </div>;
}

function BracketTeam({ name, score, winner }: { name: string; score: number; winner: boolean }) {
  return <div className={`flex items-center justify-between border-l-4 px-3 py-2 ${winner ? "border-red-700 bg-red-50" : "border-neutral-200 bg-neutral-50"}`}><p className="font-black text-neutral-950">{name}</p><p className="font-black">{score.toFixed(2)}</p></div>;
}
