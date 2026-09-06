"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, ClipboardList, LoaderCircle, Trophy } from "lucide-react";

import { FantasyTeamMark } from "@/components/league/fantasy-team-mark";
import { LeagueDataPage } from "@/components/league/league-data-page";
import PlayerAvatar from "@/components/player-avatar";
import { EmptyState, ErrorState } from "@/components/platform-ui";
import { getDraftSession } from "@/lib/draft-assistant-api";
import { getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { DraftSessionDetailResponse } from "@/types/draft-assistant";

export default function LeagueDraftSummaryPage() {
  const params = useParams<{ leagueId: string; draftId: string }>();
  const leagueId = Number(params.leagueId);
  const draftId = Number(params.draftId);

  if (!Number.isInteger(draftId) || draftId <= 0) return <ErrorState message="Invalid draft ID." />;
  return <LeagueDataPage>{() => <DraftSummary leagueId={leagueId} draftId={draftId} />}</LeagueDataPage>;
}

function DraftSummary({ leagueId, draftId }: { leagueId: number; draftId: number }) {
  const [detail, setDetail] = useState<DraftSessionDetailResponse | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void getDraftSession(draftId, controller.signal).then(setDetail).catch((requestError) => {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "Draft summary could not be loaded."));
    });
    return () => controller.abort();
  }, [draftId]);

  const grades = useMemo(() => [...(detail?.league_team_grades ?? [])].sort((a, b) => (a.draft_position ?? 999) - (b.draft_position ?? 999)), [detail]);

  if (error) return <ErrorState message={error} />;
  if (!detail) return <div className="surface flex min-h-64 items-center justify-center"><LoaderCircle className="animate-spin" size={26} /></div>;

  return <div className="space-y-6">
    <section className="surface overflow-hidden">
      <div className="grid gap-5 bg-neutral-950 px-5 py-6 text-white sm:px-6 md:grid-cols-[1fr_auto] md:items-center">
        <div><p className="text-xs font-black uppercase text-red-300">Completed draft</p><h2 className="mt-1 text-3xl font-black">{detail.session.name}</h2><p className="mt-2 text-sm font-semibold text-neutral-300">{detail.session.team_count} teams / {detail.session.round_count} rounds / {detail.picks.length} selections</p></div>
        <Link href={`/leagues/${leagueId}`} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-white px-5 py-3 text-sm font-black text-neutral-950"><ArrowLeft size={17} /> League Home</Link>
      </div>
    </section>

    <section className="surface overflow-hidden">
      <div className="flex items-center gap-3 border-b border-neutral-200 px-5 py-5 sm:px-6"><div className="flex size-10 items-center justify-center rounded-lg bg-red-700 text-white"><Trophy size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">Team results</p><h3 className="mt-1 text-2xl font-black">Draft Grades</h3></div></div>
      {grades.length === 0 ? <div className="p-5"><EmptyState message="Team grades are not available for this completed draft." /></div> : <div className="grid gap-4 p-5 md:grid-cols-2 xl:grid-cols-3">{grades.map((grade) => {
        const picks = detail.picks.filter((pick) => pick.fantasy_team_id === grade.fantasy_team_id);
        return <article key={grade.fantasy_team_id} className="overflow-hidden rounded-lg border border-neutral-200 bg-white shadow-sm"><div className="flex items-center gap-3 border-b border-neutral-100 bg-neutral-50 p-4"><FantasyTeamMark name={grade.team_name} /><div className="min-w-0 flex-1"><p className="truncate font-black text-neutral-950">{grade.team_name}</p><p className="mt-1 truncate text-xs font-semibold text-neutral-500">{grade.manager_name ?? "Manager not assigned"} / Draft spot {grade.draft_position ?? "-"}</p></div><div className="flex size-12 items-center justify-center rounded-lg bg-neutral-950 text-xl font-black text-white">{grade.draft_grade}</div></div><div className="grid grid-cols-3 border-b border-neutral-100"><GradeMetric label="Score" value={grade.draft_score.toFixed(1)} /><GradeMetric label="Est. PPR" value={grade.total_estimated_ppr.toFixed(1)} /><GradeMetric label="Players" value={String(grade.drafted_player_count)} /></div><div className="max-h-72 divide-y divide-neutral-100 overflow-y-auto">{picks.map((pick) => <Link key={pick.id} href={`/players/${encodeURIComponent(pick.player_id)}`} className="flex items-center gap-3 px-4 py-3 transition hover:bg-red-50"><PlayerAvatar name={pick.display_name} headshot={pick.headshot} size="sm" /><span className="min-w-0 flex-1"><span className="block truncate font-black text-neutral-950">{pick.display_name}</span><span className="text-xs font-bold uppercase text-neutral-500">Pick {pick.overall_pick} / {pick.position ?? "NFL"} / {pick.team ?? "FA"}</span></span></Link>)}</div></article>;
      })}</div>}
    </section>

    <section className="surface overflow-hidden">
      <div className="flex items-center gap-3 border-b border-neutral-200 px-5 py-5 sm:px-6"><div className="flex size-10 items-center justify-center rounded-lg bg-neutral-950 text-white"><ClipboardList size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">Selection log</p><h3 className="mt-1 text-2xl font-black">Complete Draft History</h3></div></div>
      <div className="divide-y divide-neutral-100">{detail.picks.map((pick) => <Link key={pick.id} href={`/players/${encodeURIComponent(pick.player_id)}`} className="grid gap-3 px-5 py-3 transition hover:bg-neutral-50 sm:grid-cols-[70px_44px_minmax(0,1fr)_minmax(140px,220px)_90px] sm:items-center"><p className="font-black text-red-700">#{pick.overall_pick}</p><PlayerAvatar name={pick.display_name} headshot={pick.headshot} size="sm" /><div className="min-w-0"><p className="truncate font-black text-neutral-950">{pick.display_name}</p><p className="text-xs font-bold uppercase text-neutral-500">{pick.position ?? "NFL"} / {pick.team ?? "FA"}</p></div><p className="truncate font-black text-neutral-700">{pick.fantasy_team_name ?? `Draft spot ${pick.drafting_team_position}`}</p><p className="text-right text-sm font-black">{pick.estimated_ppr.toFixed(1)} PPR</p></Link>)}</div>
    </section>
  </div>;
}

function GradeMetric({ label, value }: { label: string; value: string }) {
  return <div className="border-r border-neutral-100 px-3 py-3 last:border-r-0"><p className="text-xs font-black uppercase text-neutral-400">{label}</p><p className="mt-1 font-black text-neutral-950">{value}</p></div>;
}
