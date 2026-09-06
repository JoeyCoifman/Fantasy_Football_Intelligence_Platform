"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import PlayerAvatar from "@/components/player-avatar";
import { ErrorState, LoadingState } from "@/components/platform-ui";

type Projection = {
  sleeper_id: string; player_id: string | null; name: string; position: string;
  team: string; headshot: string | null; opponent: string | null; game_date: string | null;
  game_status: string; projected_points: number | null; projection_updated_at: string | null;
  availability: string; availability_label: string; injury_body_part: string | null; practice: string | null;
};
type Report = {
  players: Projection[]; source: string; players_checked_at: string; projections_checked_at: string;
};
const tones: Record<string, string> = {
  not_playing: "bg-red-50 text-red-800", injured: "bg-amber-50 text-amber-900",
  no_injury_reported: "bg-emerald-50 text-emerald-800", unknown: "bg-neutral-100 text-neutral-700",
};

export default function ProjectionsPage() {
  const [week, setWeek] = useState(1);
  const [scoring, setScoring] = useState("ppr");
  const [query, setQuery] = useState("");
  const [position, setPosition] = useState("");
  const [status, setStatus] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setLoading(true); setError("");
      try {
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/weekly-projections?season=2026&week=${week}&scoring=${scoring}`, { signal: controller.signal });
        if (!response.ok) throw new Error("Weekly projections and availability could not be loaded.");
        const data: Report = await response.json();
        if (!controller.signal.aborted) setReport(data);
      } catch (failure) {
        if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Unable to load projections.");
      } finally { if (!controller.signal.aborted) setLoading(false); }
    }
    void load();
    return () => controller.abort();
  }, [week, scoring, revision]);
  const players = report?.players.filter(p =>
    `${p.name} ${p.team}`.toLowerCase().includes(query.toLowerCase()) &&
    (!position || p.position === position) && (!status || p.availability === status)
  ) ?? [];
  return (
    <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6" style={{ letterSpacing: 0 }}>
      <header className="flex items-center justify-between gap-3 border-b border-neutral-200 pb-4">
        <div><p className="text-sm font-semibold text-red-700">2026 NFL Season</p><h1 className="text-2xl font-bold text-neutral-950">Weekly Projections</h1></div>
        <button type="button" title="Refresh projections" aria-label="Refresh projections" disabled={loading} onClick={() => setRevision(n => n + 1)} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md border border-neutral-300 disabled:opacity-40"><RefreshCw size={18} className={loading ? "animate-spin" : ""} /></button>
      </header>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <label className="text-sm font-semibold">Week<select className="field-control mt-1 px-3 py-2" value={week} onChange={e => setWeek(Number(e.target.value))}>{Array.from({ length: 18 }, (_, i) => <option key={i} value={i + 1}>Week {i + 1}</option>)}</select></label>
        <label className="text-sm font-semibold">Scoring<select className="field-control mt-1 px-3 py-2" value={scoring} onChange={e => setScoring(e.target.value)}><option value="ppr">PPR</option><option value="half_ppr">Half PPR</option><option value="standard">Standard</option></select></label>
        <label className="text-sm font-semibold">Position<select className="field-control mt-1 px-3 py-2" value={position} onChange={e => setPosition(e.target.value)}><option value="">All positions</option>{["QB", "RB", "WR", "TE", "K", "DST"].map(p => <option key={p}>{p}</option>)}</select></label>
        <label className="text-sm font-semibold">Current availability<select className="field-control mt-1 px-3 py-2" value={status} onChange={e => setStatus(e.target.value)}><option value="">All statuses</option><option value="no_injury_reported">No injury reported</option><option value="injured">Injury reported</option><option value="not_playing">Out / unavailable</option><option value="unknown">Unknown</option></select></label>
        <label className="col-span-2 text-sm font-semibold lg:col-span-1">Player or team<div className="relative mt-1"><Search size={16} className="absolute left-3 top-3 text-neutral-500" /><input className="field-control py-2 pl-9 pr-3" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search players" /></div></label>
      </div>
      {loading ? <LoadingState label="Loading weekly projections..." /> : error ? <ErrorState message={error} /> : report && <>
        <div className="flex flex-wrap justify-between gap-2 text-xs text-neutral-600">
          <span>{players.length} players | <a className="underline" href="https://sleeper.com" target="_blank" rel="noreferrer">{report.source}</a></span>
          <span>Availability checked {new Date(report.players_checked_at).toLocaleString()}</span>
        </div>
        <p className="text-xs text-neutral-600">Current injury reports are not confirmed game-day active lists. Projection timestamps are shown per player.</p>
        <div className="overflow-x-auto border-y border-neutral-200">
          <table className="w-full min-w-[700px] text-left text-sm">
            <thead className="bg-neutral-100 text-xs text-neutral-600"><tr>{["Player", "Game", "Projected points", "Current availability"].map(h => <th key={h} className="px-3 py-3 font-semibold">{h}</th>)}</tr></thead>
            <tbody>{players.map(p => <tr key={p.sleeper_id} className="border-t border-neutral-100 bg-white">
              <td className="px-3 py-3"><div className="flex items-center gap-3"><PlayerAvatar name={p.name} headshot={p.headshot} size="sm" /><div>{p.player_id ? <Link className="font-semibold text-neutral-950 hover:underline" href={`/players/${p.player_id}`}>{p.name}</Link> : <span className="font-semibold">{p.name}</span>}<div className="text-xs text-neutral-500">{p.position} | {p.team}</div></div></div></td>
              <td className="px-3 py-3">{p.opponent ? `vs ${p.opponent}` : p.game_status === "bye" ? "Bye week" : "Schedule unavailable"}<div className="text-xs text-neutral-500">{p.game_date}</div></td>
              <td className="px-3 py-3 tabular-nums"><span className="font-semibold">{p.projected_points === null ? "Unavailable" : p.projected_points.toFixed(1)}</span><div className="text-xs text-neutral-500">{p.projection_updated_at ? new Date(p.projection_updated_at).toLocaleString() : ""}</div></td>
              <td className="px-3 py-3"><span className={`inline-block rounded px-2 py-1 text-xs font-semibold ${tones[p.availability] ?? tones.unknown}`}>{p.availability_label}</span><div className="mt-1 text-xs text-neutral-500">{[p.injury_body_part, p.practice].filter(Boolean).join(" | ")}</div></td>
            </tr>)}</tbody>
          </table>
          {!players.length && <p className="p-6 text-sm text-neutral-600">No players match these filters.</p>}
        </div>
      </>}
    </main>
  );
}
