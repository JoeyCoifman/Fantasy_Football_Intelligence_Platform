"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CirclePlus, Gavel, LoaderCircle, Search } from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import PlayerAvatar from "@/components/player-avatar";
import { EmptyState } from "@/components/platform-ui";
import {
  createWaiverClaim,
  getLeagueLineup,
  getLeaguePlayers,
  transactLeagueRoster,
} from "@/lib/fantasy-team-api";
import { formatLeagueStatus, getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { FantasyLeague } from "@/types/fantasy-team";
import type { LeaguePlayerAvailability, LineupPlayer } from "@/types/league-season";

const POSITIONS = ["", "QB", "RB", "WR", "TE", "K", "DST"];

export default function LeaguePlayersPage() {
  return <LeagueDataPage>{(league) => <PlayersExperience league={league} />}</LeagueDataPage>;
}

function PlayersExperience({ league }: { league: FantasyLeague }) {
  const [players, setPlayers] = useState<LeaguePlayerAvailability[]>([]);
  const [roster, setRoster] = useState<LineupPlayer[]>([]);
  const [query, setQuery] = useState("");
  const [position, setPosition] = useState("");
  const [dropPlayerId, setDropPlayerId] = useState("");
  const [bid, setBid] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [pendingId, setPendingId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const [nextPlayers, lineup] = await Promise.all([
        getLeaguePlayers(league.id, { search: query, position: position || undefined, limit: 75 }, signal),
        getLeagueLineup(league.id, undefined, signal),
      ]);
      setPlayers(nextPlayers); setRoster(lineup.players); setError("");
    } catch (requestError) {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "League players could not be loaded."));
    } finally { if (!signal?.aborted) setIsLoading(false); }
  }, [league.id, position, query]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => void load(controller.signal), 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [load]);

  function submit(event: FormEvent) { event.preventDefault(); setIsLoading(true); void load(); }

  async function add(player: LeaguePlayerAvailability) {
    setPendingId(player.player_id); setError(""); setNotice("");
    try {
      const result = await transactLeagueRoster(league.id, {
        add_player_id: player.player_id,
        drop_player_id: dropPlayerId || null,
      });
      setNotice(result.message); setDropPlayerId(""); await load();
    } catch (requestError) { setError(getReadableErrorMessage(requestError, "Player could not be added.")); }
    finally { setPendingId(""); }
  }

  async function claim(player: LeaguePlayerAvailability) {
    setPendingId(player.player_id); setError(""); setNotice("");
    try {
      const result = await createWaiverClaim(league.id, {
        player_id: player.player_id,
        drop_player_id: dropPlayerId || null,
        bid_amount: league.use_faab ? bid : 0,
      });
      setNotice(`Claim submitted. Processing ${new Date(result.process_at).toLocaleString()}.`);
      setDropPlayerId(""); setBid(0);
    } catch (requestError) { setError(getReadableErrorMessage(requestError, "Waiver claim could not be submitted.")); }
    finally { setPendingId(""); }
  }

  return <div className="surface overflow-hidden">
    <div className="flex items-start gap-3 border-b border-neutral-100 px-5 py-5"><div className="rounded-lg bg-neutral-900 p-2 text-white"><Search size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">League Players</p><h2 className="mt-1 text-2xl font-black text-neutral-950">Free Agents & Ownership</h2></div></div>
    <form onSubmit={submit} className="grid gap-3 border-b border-neutral-100 p-5 lg:grid-cols-[1fr_140px_220px_120px_auto]">
      <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search player name" className="field-control px-4 py-3 font-semibold" />
      <select value={position} onChange={(event) => setPosition(event.target.value)} className="field-control px-3 py-3 font-black">{POSITIONS.map((item) => <option key={item || "all"} value={item}>{item || "All positions"}</option>)}</select>
      <select value={dropPlayerId} onChange={(event) => setDropPlayerId(event.target.value)} className="field-control min-w-0 px-3 py-3 font-semibold"><option value="">No corresponding drop</option>{roster.map((player) => <option key={player.player_id} value={player.player_id}>Drop {player.display_name}</option>)}</select>
      {league.use_faab ? <input aria-label="FAAB bid" type="number" min={league.allow_zero_faab_bids ? 0 : 1} value={bid} onChange={(event) => setBid(Number(event.target.value))} className="field-control px-3 py-3 font-black" /> : <div className="flex items-center px-3 text-sm font-black text-neutral-500">Priority claims</div>}
      <button type="submit" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-neutral-900 px-5 py-3 text-sm font-black text-white"><Search size={17} /> Search</button>
    </form>
    {(error || notice) && <p className={`m-5 rounded-lg border px-4 py-3 font-semibold ${error ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{error || notice}</p>}
    {isLoading ? <div className="flex min-h-48 items-center justify-center"><LoaderCircle className="animate-spin" size={24} /></div> : players.length === 0 ? <div className="p-5"><EmptyState message="No players matched those filters." /></div> : <div className="divide-y divide-neutral-100">{players.map((player) => <div key={player.player_id} className="grid gap-3 px-5 py-4 md:grid-cols-[minmax(0,1fr)_100px_220px_130px] md:items-center"><Link href={`/players/${encodeURIComponent(player.player_id)}`} className="flex min-w-0 items-center gap-3 group"><PlayerAvatar name={player.display_name} headshot={player.headshot} size="sm" /><span className="min-w-0"><span className="block truncate font-black text-neutral-950 group-hover:text-red-700">{player.display_name}</span><span className="mt-1 block text-xs font-bold uppercase text-neutral-500">{player.position ?? "NFL"} / {player.nfl_team ?? "FA"}</span></span></Link><p className="font-black">{player.position ?? "-"}</p><div><p className="font-black text-neutral-800">{player.fantasy_team_name ?? formatLeagueStatus(player.availability)}</p>{player.waivers_until && <p className="mt-1 text-xs font-semibold text-neutral-500">Until {new Date(player.waivers_until).toLocaleString()}</p>}</div><div className="flex justify-end">{player.can_add ? <button type="button" disabled={pendingId === player.player_id} onClick={() => void add(player)} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-red-700 px-4 py-2 text-sm font-black text-white disabled:bg-neutral-400"><CirclePlus size={16} /> Add</button> : !player.fantasy_team_id && player.can_claim ? <button type="button" disabled={pendingId === player.player_id} onClick={() => void claim(player)} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-red-700 px-4 py-2 text-sm font-black text-red-700 disabled:border-neutral-300 disabled:text-neutral-400"><Gavel size={16} /> Claim</button> : <span className="text-xs font-black uppercase text-neutral-400">Unavailable</span>}</div></div>)}</div>}
  </div>;
}
