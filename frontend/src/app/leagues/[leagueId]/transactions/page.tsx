"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeftRight, ArrowRight, Check, Clock3, Inbox, LoaderCircle, Play, Send, X } from "lucide-react";

import { FantasyTeamMark } from "@/components/league/fantasy-team-mark";
import { LeagueDataPage } from "@/components/league/league-data-page";
import PlayerAvatar from "@/components/player-avatar";
import { EmptyState } from "@/components/platform-ui";
import {
  actOnLeagueTrade, cancelWaiverClaim, fetchFantasyTeam, getLeagueLineup,
  listFantasyTeams, listLeagueTrades, listWaiverClaims, processLeagueWaivers,
  proposeLeagueTrade, reviewLeagueTrade,
} from "@/lib/fantasy-team-api";
import { formatLeagueStatus, getReadableErrorMessage, isAbortError } from "@/lib/league-format";
import type { FantasyLeague, FantasyTeamResponse } from "@/types/fantasy-team";
import type { LeagueTrade, LineupPlayer, WaiverClaim } from "@/types/league-season";

export default function LeagueTransactionsPage() {
  return <LeagueDataPage>{(league) => <TransactionsExperience league={league} />}</LeagueDataPage>;
}

function TransactionsExperience({ league }: { league: FantasyLeague }) {
  const [trades, setTrades] = useState<LeagueTrade[]>([]);
  const [claims, setClaims] = useState<WaiverClaim[]>([]);
  const [teams, setTeams] = useState<FantasyTeamResponse[]>([]);
  const [roster, setRoster] = useState<LineupPlayer[]>([]);
  const [recipientRoster, setRecipientRoster] = useState<LineupPlayer[]>([]);
  const [myTeamId, setMyTeamId] = useState<number | null>(null);
  const [recipientId, setRecipientId] = useState(0);
  const [offered, setOffered] = useState<string[]>([]);
  const [requested, setRequested] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isWorking, setIsWorking] = useState(false);
  const [isRecipientLoading, setIsRecipientLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const [nextTrades, nextClaims, nextTeams, lineup] = await Promise.all([
        listLeagueTrades(league.id, signal), listWaiverClaims(league.id, signal),
        listFantasyTeams({ leagueId: league.id }, signal), getLeagueLineup(league.id, undefined, signal),
      ]);
      setTrades(nextTrades); setClaims(nextClaims); setTeams(nextTeams);
      setRoster(lineup.players); setMyTeamId(lineup.team_id);
      setRecipientId((current) => current || nextTeams.find((team) => team.id !== lineup.team_id)?.id || 0);
      setError("");
    } catch (requestError) {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "Transactions could not be loaded."));
    } finally { if (!signal?.aborted) setIsLoading(false); }
  }, [league.id]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => void load(controller.signal), 0);
    const interval = window.setInterval(() => void load(controller.signal), 10000);
    return () => { window.clearTimeout(timer); window.clearInterval(interval); controller.abort(); };
  }, [load]);

  useEffect(() => {
    if (!recipientId) return;
    const controller = new AbortController();
    void fetchFantasyTeam(recipientId, controller.signal).then((detail) => {
      setRecipientRoster(detail.roster.map((player) => ({
        player_id: player.player_id, display_name: player.display_name ?? player.player_id,
        position: player.position, nfl_team: player.latest_team, headshot: player.headshot,
        slot: player.roster_slot, is_starter: player.is_starter, is_locked: false, fantasy_points: 0,
      })));
    }).catch((requestError) => {
      if (!isAbortError(requestError)) setError(getReadableErrorMessage(requestError, "Team roster could not be loaded."));
    }).finally(() => { if (!controller.signal.aborted) setIsRecipientLoading(false); });
    return () => controller.abort();
  }, [recipientId]);

  const myTeam = teams.find((team) => team.id === myTeamId) ?? null;
  const recipientTeam = teams.find((team) => team.id === recipientId) ?? null;
  const teamLookup = useMemo(() => new Map(teams.map((team) => [team.id, team])), [teams]);

  function toggle(id: string, setter: React.Dispatch<React.SetStateAction<string[]>>) {
    setter((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  }

  async function propose(event: FormEvent) {
    event.preventDefault(); setError(""); setNotice("");
    if (!recipientId || !offered.length || !requested.length) {
      setError("Choose a trade partner and at least one player from each team."); return;
    }
    setIsWorking(true);
    try {
      await proposeLeagueTrade(league.id, { recipient_team_id: recipientId, offered_player_ids: offered, requested_player_ids: requested, message: message || null });
      setOffered([]); setRequested([]); setMessage("");
      setNotice(`Trade offer sent to ${recipientTeam?.name ?? "the selected team"}.`); await load();
    } catch (requestError) { setError(getReadableErrorMessage(requestError, "Trade could not be proposed.")); }
    finally { setIsWorking(false); }
  }

  async function tradeAction(trade: LeagueTrade, action: "accept" | "reject" | "cancel" | "approve" | "veto") {
    setIsWorking(true); setError(""); setNotice("");
    try {
      if (action === "approve" || action === "veto") await reviewLeagueTrade(league.id, trade.id, action);
      else await actOnLeagueTrade(league.id, trade.id, action);
      setNotice(`Trade ${action} recorded.`); await load();
    } catch (requestError) { setError(getReadableErrorMessage(requestError, "Trade could not be updated.")); }
    finally { setIsWorking(false); }
  }

  async function processWaivers() {
    setIsWorking(true); setError(""); setNotice("");
    try {
      const result = await processLeagueWaivers(league.id);
      setNotice(`${result.processed_claims} claims processed; ${result.successful_claims} successful.`); await load();
    } catch (requestError) { setError(getReadableErrorMessage(requestError, "Waivers could not be processed.")); }
    finally { setIsWorking(false); }
  }

  if (isLoading) return <div className="surface flex min-h-64 items-center justify-center"><LoaderCircle className="animate-spin" size={26} /></div>;

  return <div className="space-y-6">
    <section className="surface overflow-hidden">
      <div className="grid gap-5 bg-neutral-950 px-5 py-6 text-white md:grid-cols-[1fr_auto] md:items-center sm:px-6">
        <div><p className="text-xs font-black uppercase text-red-300">League marketplace</p><h2 className="mt-1 text-3xl font-black">Trades & Waivers</h2><p className="mt-2 max-w-2xl text-sm font-semibold text-neutral-300">Build a clear two-team offer, review every incoming package, and manage your waiver priority.</p></div>
        <div className="grid grid-cols-2 gap-3"><HeaderMetric label="Open trades" value={String(trades.filter((trade) => ["pending", "review"].includes(trade.status)).length)} /><HeaderMetric label="Waiver claims" value={String(claims.filter((claim) => claim.status === "pending").length)} /></div>
      </div>
    </section>

    {(error || notice) && <p className={`rounded-lg border px-4 py-3 font-semibold ${error ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{error || notice}</p>}

    <section className="surface overflow-hidden">
      <div className="border-b border-neutral-200 px-5 py-5 sm:px-6"><div className="flex items-center gap-3"><div className="flex size-10 items-center justify-center rounded-lg bg-red-700 text-white"><ArrowLeftRight size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">Trade builder</p><h3 className="mt-1 text-2xl font-black text-neutral-950">Choose who you are trading with</h3></div></div></div>
      <div className="border-b border-neutral-200 bg-neutral-50 px-5 py-5 sm:px-6">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {teams.filter((team) => team.id !== myTeamId).map((team) => {
            const selected = team.id === recipientId;
            return <button key={team.id} type="button" onClick={() => { setIsRecipientLoading(true); setRecipientId(team.id); setRecipientRoster([]); setRequested([]); }} className={`flex min-h-20 items-center gap-3 rounded-lg border px-3 py-3 text-left transition ${selected ? "border-red-700 bg-white ring-2 ring-red-700/15" : "border-neutral-200 bg-white hover:border-neutral-400"}`}>
              <FantasyTeamMark name={team.name} favoriteTeam={team.favorite_nfl_team} size="sm" />
              <span className="min-w-0 flex-1"><span className="block truncate font-black text-neutral-950">{team.name}</span><span className="mt-1 block truncate text-xs font-semibold text-neutral-500">{team.owner_name ?? "Manager not assigned"}</span></span>{selected && <Check className="shrink-0 text-red-700" size={18} />}
            </button>;
          })}
        </div>
      </div>
      <form onSubmit={propose}>
        <div className="grid lg:grid-cols-[minmax(0,1fr)_72px_minmax(0,1fr)]">
          <TradeSide eyebrow="Your team gives" team={myTeam} players={roster} selected={offered} onToggle={(id) => toggle(id, setOffered)} />
          <div className="hidden items-center justify-center border-x border-neutral-200 bg-neutral-50 lg:flex"><div className="flex size-11 items-center justify-center rounded-full bg-neutral-950 text-white"><ArrowRight size={20} /></div></div>
          <TradeSide eyebrow="You receive from" team={recipientTeam} players={recipientRoster} selected={requested} onToggle={(id) => toggle(id, setRequested)} loading={isRecipientLoading} />
        </div>
        <div className="grid gap-4 border-t border-neutral-200 bg-neutral-50 px-5 py-5 sm:px-6 lg:grid-cols-[1fr_auto] lg:items-end">
          <label className="block"><span className="text-xs font-black uppercase text-neutral-500">Message to {recipientTeam?.name ?? "trade partner"}</span><textarea value={message} onChange={(event) => setMessage(event.target.value)} rows={2} placeholder="Add context to your offer" className="field-control mt-2 w-full resize-none px-4 py-3 font-semibold" /></label>
          <button type="submit" disabled={isWorking || !recipientId || !offered.length || !requested.length} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-red-700 px-6 py-3 text-sm font-black text-white disabled:bg-neutral-300">{isWorking ? <LoaderCircle className="animate-spin" size={17} /> : <Send size={17} />} Send Trade Offer</button>
        </div>
      </form>
    </section>

    <section className="surface overflow-hidden">
      <SectionTitle icon={<Inbox size={20} />} eyebrow="Trade inbox" title="Offers and decisions" />
      {trades.length === 0 ? <div className="p-5"><EmptyState message="No league trades have been proposed yet." /></div> : <div className="divide-y divide-neutral-200">{trades.map((trade) => <TradeRow key={trade.id} trade={trade} teams={teamLookup} reviewHours={league.trade_review_hours} isCommissioner={league.current_user_role === "commissioner"} myTeamId={myTeamId} disabled={isWorking} onAction={tradeAction} />)}</div>}
    </section>

    <section className="surface overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-5 sm:px-6"><div className="flex items-center gap-3"><div className="flex size-10 items-center justify-center rounded-lg bg-neutral-950 text-white"><Clock3 size={20} /></div><div><p className="text-xs font-black uppercase text-red-700">Waiver queue</p><h3 className="mt-1 text-2xl font-black">Your pending claims</h3></div></div>{league.current_user_role === "commissioner" && <button type="button" onClick={() => void processWaivers()} disabled={isWorking} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-neutral-950 px-4 py-2 text-sm font-black text-white disabled:bg-neutral-400"><Play size={16} /> Process Due Claims</button>}</div>
      {claims.length === 0 ? <div className="p-5"><EmptyState message="Your waiver claims will appear here after you submit them from Players." /></div> : <div className="grid gap-3 p-5 md:grid-cols-2 xl:grid-cols-3">{claims.map((claim) => <WaiverCard key={claim.id} claim={claim} league={league} disabled={isWorking} onCancel={() => void cancelWaiverClaim(league.id, claim.id).then(() => load())} />)}</div>}
    </section>
  </div>;
}

function HeaderMetric({ label, value }: { label: string; value: string }) {
  return <div className="min-w-28 rounded-lg border border-white/15 bg-white/10 px-4 py-3"><p className="text-xs font-black uppercase text-neutral-300">{label}</p><p className="mt-1 text-2xl font-black">{value}</p></div>;
}

function SectionTitle({ icon, eyebrow, title }: { icon: React.ReactNode; eyebrow: string; title: string }) {
  return <div className="border-b border-neutral-200 px-5 py-5 sm:px-6"><div className="flex items-center gap-3"><div className="flex size-10 items-center justify-center rounded-lg bg-neutral-950 text-white">{icon}</div><div><p className="text-xs font-black uppercase text-red-700">{eyebrow}</p><h3 className="mt-1 text-2xl font-black">{title}</h3></div></div></div>;
}

function TradeSide({ eyebrow, team, players, selected, onToggle, loading = false }: { eyebrow: string; team: FantasyTeamResponse | null; players: LineupPlayer[]; selected: string[]; onToggle: (id: string) => void; loading?: boolean }) {
  return <div className="min-w-0 px-5 py-5 sm:px-6">
    <div className="flex items-center gap-3"><FantasyTeamMark name={team?.name ?? "Select team"} favoriteTeam={team?.favorite_nfl_team} /><div className="min-w-0"><p className="text-xs font-black uppercase text-red-700">{eyebrow}</p><p className="mt-1 truncate text-lg font-black text-neutral-950">{team?.name ?? "Select a trade partner"}</p><p className="truncate text-xs font-semibold text-neutral-500">{selected.length} player{selected.length === 1 ? "" : "s"} selected</p></div></div>
    <div className="mt-4 max-h-[420px] space-y-2 overflow-y-auto pr-1">{loading ? <div className="flex min-h-40 items-center justify-center"><LoaderCircle className="animate-spin text-red-700" size={24} /></div> : players.length ? players.map((player) => {
      const checked = selected.includes(player.player_id);
      return <label key={player.player_id} className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-3 transition ${checked ? "border-red-700 bg-red-50" : "border-neutral-200 hover:border-neutral-400"}`}><input type="checkbox" checked={checked} onChange={() => onToggle(player.player_id)} className="size-4 accent-red-700" /><Link href={`/players/${encodeURIComponent(player.player_id)}`} onClick={(event) => event.stopPropagation()}><PlayerAvatar name={player.display_name} headshot={player.headshot} size="sm" /></Link><span className="min-w-0 flex-1"><Link href={`/players/${encodeURIComponent(player.player_id)}`} onClick={(event) => event.stopPropagation()} className="block truncate font-black text-neutral-950 hover:text-red-700">{player.display_name}</Link><span className="mt-1 block text-xs font-bold uppercase text-neutral-500">{player.position ?? "NFL"} / {player.nfl_team ?? "FA"} / {player.slot}</span></span>{checked && <Check className="shrink-0 text-red-700" size={18} />}</label>;
    }) : <p className="rounded-lg border border-dashed border-neutral-300 px-4 py-10 text-center text-sm font-semibold text-neutral-500">No rostered players available.</p>}</div>
  </div>;
}

function TradeRow({ trade, teams, reviewHours, isCommissioner, myTeamId, disabled, onAction }: { trade: LeagueTrade; teams: Map<number, FantasyTeamResponse>; reviewHours: number; isCommissioner: boolean; myTeamId: number | null; disabled: boolean; onAction: (trade: LeagueTrade, action: "accept" | "reject" | "cancel" | "approve" | "veto") => void }) {
  const incoming = trade.recipient_team_id === myTeamId;
  const proposer = teams.get(trade.proposer_team_id); const recipient = teams.get(trade.recipient_team_id);
  const proposerGives = trade.assets.filter((asset) => asset.from_team_id === trade.proposer_team_id);
  const recipientGives = trade.assets.filter((asset) => asset.from_team_id === trade.recipient_team_id);
  return <article className="px-5 py-5 sm:px-6">
    <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex items-center gap-3"><FantasyTeamMark name={trade.proposer_team_name} favoriteTeam={proposer?.favorite_nfl_team} size="sm" /><ArrowRight className="text-neutral-400" size={18} /><FantasyTeamMark name={trade.recipient_team_name} favoriteTeam={recipient?.favorite_nfl_team} size="sm" /><div><p className="font-black text-neutral-950">{incoming ? `${trade.proposer_team_name} sent you an offer` : `Offer to ${trade.recipient_team_name}`}</p><p className="mt-1 text-xs font-semibold text-neutral-500">Trade #{trade.id} / {new Date(trade.created_at).toLocaleString()}</p></div></div><span className={`rounded-full px-3 py-1 text-xs font-black uppercase ${trade.status === "pending" ? "bg-amber-100 text-amber-800" : trade.status === "completed" ? "bg-green-100 text-green-800" : "bg-neutral-100 text-neutral-600"}`}>{formatLeagueStatus(trade.status)}</span></div>
    <div className="mt-4 grid gap-3 md:grid-cols-[1fr_40px_1fr] md:items-stretch"><TradePackage label={`${trade.proposer_team_name} gives`} assets={proposerGives} /><div className="hidden items-center justify-center md:flex"><ArrowLeftRight className="text-neutral-400" size={20} /></div><TradePackage label={`${trade.recipient_team_name} gives`} assets={recipientGives} /></div>
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-neutral-100 pt-4"><div><p className="text-sm font-semibold text-neutral-600">{trade.message ? `“${trade.message}”` : "No message included."}</p><p className="mt-1 flex items-center gap-1.5 text-xs font-black text-neutral-500"><Clock3 size={13} /> {tradeTimingLabel(trade, reviewHours)}</p></div><div className="flex flex-wrap gap-2">{trade.status === "pending" && incoming && <><Action icon={<Check size={15} />} label="Accept" primary disabled={disabled} onClick={() => onAction(trade, "accept")} /><Action icon={<X size={15} />} label="Reject" disabled={disabled} onClick={() => onAction(trade, "reject")} /></>}{trade.status === "pending" && !incoming && <Action icon={<X size={15} />} label="Cancel Offer" disabled={disabled} onClick={() => onAction(trade, "cancel")} />}{trade.status === "review" && isCommissioner && <><Action icon={<Check size={15} />} label="Approve" primary disabled={disabled} onClick={() => onAction(trade, "approve")} /><Action icon={<X size={15} />} label="Veto" disabled={disabled} onClick={() => onAction(trade, "veto")} /></>}</div></div>
  </article>;
}

function TradePackage({ label, assets }: { label: string; assets: LeagueTrade["assets"] }) {
  return <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-3"><p className="mb-2 text-xs font-black uppercase text-neutral-500">{label}</p><div className="space-y-2">{assets.map((asset) => <Link href={`/players/${encodeURIComponent(asset.player_id)}`} key={asset.player_id} className="flex items-center gap-3 rounded-lg bg-white px-3 py-2 transition hover:ring-2 hover:ring-red-100"><PlayerAvatar name={asset.display_name} headshot={null} size="sm" /><div className="min-w-0"><p className="truncate font-black text-neutral-950 hover:text-red-700">{asset.display_name}</p><p className="text-xs font-bold text-neutral-500">{asset.position ?? "NFL"}</p></div></Link>)}</div></div>;
}

function WaiverCard({ claim, league, disabled, onCancel }: { claim: WaiverClaim; league: FantasyLeague; disabled: boolean; onCancel: () => void }) {
  return <article className="rounded-lg border border-neutral-200 bg-white p-4 shadow-sm"><div className="flex items-start gap-3"><Link href={`/players/${encodeURIComponent(claim.player_id)}`}><PlayerAvatar name={claim.player_display_name ?? claim.player_id} headshot={claim.player_headshot} /></Link><div className="min-w-0 flex-1"><Link href={`/players/${encodeURIComponent(claim.player_id)}`} className="truncate font-black text-neutral-950 hover:text-red-700">{claim.player_display_name ?? claim.player_id}</Link><p className="mt-1 text-xs font-bold uppercase text-neutral-500">{claim.player_position ?? "Player"} / {formatLeagueStatus(claim.status)}</p></div>{claim.status === "pending" && <button type="button" title="Cancel claim" aria-label={`Cancel claim for ${claim.player_display_name ?? claim.player_id}`} disabled={disabled} onClick={onCancel} className="inline-flex size-9 items-center justify-center rounded-lg border border-red-200 text-red-700 hover:bg-red-50"><X size={16} /></button>}</div><div className="mt-4 grid grid-cols-2 gap-3 border-t border-neutral-100 pt-3 text-sm"><div><p className="text-xs font-black uppercase text-neutral-400">Cost</p><p className="mt-1 font-black">{league.use_faab ? `$${claim.bid_amount}` : `Priority #${claim.priority_at_submit}`}</p></div><div><p className="text-xs font-black uppercase text-neutral-400">Processes</p><p className="mt-1 font-black">{new Date(claim.process_at).toLocaleString()}</p></div></div>{claim.drop_player_display_name && <p className="mt-3 rounded-lg bg-neutral-50 px-3 py-2 text-xs font-semibold text-neutral-600">Drop if successful: <span className="font-black text-neutral-900">{claim.drop_player_display_name}</span></p>}{claim.failure_reason && <p className="mt-3 text-xs font-semibold text-red-700">{claim.failure_reason}</p>}</article>;
}

function tradeTimingLabel(trade: LeagueTrade, reviewHours: number) {
  if (trade.status === "review" && trade.review_expires_at) return `Finalizes ${new Date(trade.review_expires_at).toLocaleString()}; both player packages transfer then`;
  if (trade.status === "completed" && trade.resolved_at) return `Completed ${new Date(trade.resolved_at).toLocaleString()}`;
  if (["rejected", "cancelled", "vetoed"].includes(trade.status) && trade.resolved_at) return `Closed ${new Date(trade.resolved_at).toLocaleString()}`;
  if (trade.status === "pending") return reviewHours > 0 ? `After acceptance: ${reviewHours}-hour review, then both player packages transfer automatically` : "Both player packages transfer immediately when the receiving team accepts";
  return formatLeagueStatus(trade.status);
}

function Action({ icon, label, disabled, onClick, primary = false }: { icon: React.ReactNode; label: string; disabled: boolean; onClick: () => void; primary?: boolean }) {
  return <button type="button" disabled={disabled} onClick={onClick} className={`inline-flex min-h-9 items-center gap-2 rounded-lg px-3 py-2 text-xs font-black uppercase disabled:opacity-40 ${primary ? "bg-red-700 text-white" : "border border-neutral-300 bg-white text-neutral-700"}`}>{icon}{label}</button>;
}
