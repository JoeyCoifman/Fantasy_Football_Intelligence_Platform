"use client";

import {
  ArrowLeftRight,
  Award,
  Info,
  LoaderCircle,
  Plus,
  Search,
  Shield,
  Trash2,
  TrendingUp,
} from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
} from "react";

import { AIAnalysisCard } from "@/components/ai-analysis-card";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import PlayerAvatar from "@/components/player-avatar";
import { PageHeader } from "@/components/platform-ui";
import {
  getAIAdvisorStatus,
  requestTradeAIAnalysis,
} from "@/lib/ai-advisor-api";
import { cleanAIText } from "@/lib/ai-display";
import type {
  AIAdvisorResponse,
  AITradeAnalysisRequest,
} from "@/types/ai-advisor";
import type {
  PaginatedPlayersResponse,
  PlayerSearchResult,
} from "@/types/player";
import type {
  ScoringFormat,
  TradeAlgorithmVerdict,
  TradeAnalyzeRequest,
  TradeAnalyzeResponse,
  TradePlayerValue,
} from "@/types/trade-analyzer";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

const SEARCH_DELAY_MS = 300;
const MAX_PLAYERS_PER_SIDE = 10;
const CURRENT_TEAM_STORAGE_KEY =
  "fantasy-iq-current-team-id";

type TradeSide = "TEAM_A" | "TEAM_B";

export default function TradeAnalyzerPage() {
  const [teamAPlayers, setTeamAPlayers] = useState<
    PlayerSearchResult[]
  >([]);

  const [teamBPlayers, setTeamBPlayers] = useState<
    PlayerSearchResult[]
  >([]);

  const [season, setSeason] = useState(2025);
  const [scoringFormat, setScoringFormat] =
    useState<ScoringFormat>("ppr");

  const [analysis, setAnalysis] =
    useState<TradeAnalyzeResponse | null>(null);
  const [tradeAiAnalysis, setTradeAiAnalysis] =
    useState<AIAdvisorResponse | null>(null);
  const [isTradeAiLoading, setIsTradeAiLoading] =
    useState(false);
  const [tradeAiMessage, setTradeAiMessage] =
    useState("");

  const [isAnalyzing, setIsAnalyzing] =
    useState(false);

  const [analysisError, setAnalysisError] =
    useState("");

  const latestAnalysisRequestKey =
    useRef("");

  const canAnalyze =
    teamAPlayers.length > 0 &&
    teamBPlayers.length > 0 &&
    !isAnalyzing;

  function clearAnalysis() {
    latestAnalysisRequestKey.current = "";
    setAnalysis(null);
    setTradeAiAnalysis(null);
    setIsTradeAiLoading(false);
    setTradeAiMessage("");
  }

  async function analyzeTrade() {
    if (!API_BASE_URL) {
      setAnalysisError(
        "The frontend API address is not configured.",
      );
      return;
    }

    if (
      teamAPlayers.length === 0 ||
      teamBPlayers.length === 0
    ) {
      setAnalysisError(
        "Add at least one player to both sides.",
      );
      return;
    }

    const requestPayload: TradeAnalyzeRequest = {
      team_a_player_ids: teamAPlayers.map(
        (player) => player.gsis_id,
      ),
      team_b_player_ids: teamBPlayers.map(
        (player) => player.gsis_id,
      ),
      season,
      season_type: "REG",
      scoring_format: scoringFormat,
      include_ai: true,
      fantasy_team_id: readCurrentTeamId(),
    };

    const requestKey = JSON.stringify(
      requestPayload,
    );

    setIsAnalyzing(true);
    setAnalysisError("");
    clearAnalysis();
    latestAnalysisRequestKey.current =
      requestKey;

    try {
      const response = await fetch(
        `${API_BASE_URL}/trade-analyzer/analyze`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(
            requestPayload,
          ),
        },
      );

      if (!response.ok) {
        const errorBody = await response
          .json()
          .catch(() => null);

        const errorMessage =
          typeof errorBody?.detail === "string"
            ? errorBody.detail
            : `Trade request failed with status ${response.status}.`;

        throw new Error(errorMessage);
      }

      const data: TradeAnalyzeResponse =
        await response.json();

      if (
        latestAnalysisRequestKey.current ===
        requestKey
      ) {
        setAnalysis(data);
        void loadTradeAI(
          requestKey,
          requestPayload,
          data,
        );
      }
    } catch (error) {
      console.error(error);

      if (
        latestAnalysisRequestKey.current ===
        requestKey
      ) {
        setAnalysisError(
          error instanceof Error
            ? error.message
            : "The trade could not be analyzed.",
        );
      }
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function loadTradeAI(
    requestKey: string,
    requestPayload: TradeAnalyzeRequest,
    deterministicAnalysis: TradeAnalyzeResponse,
  ) {
    setTradeAiAnalysis(
      deterministicAnalysis.ai_analysis ?? null,
    );

    if (deterministicAnalysis.ai_analysis) {
      setIsTradeAiLoading(false);
      setTradeAiMessage("");
      return;
    }

    setIsTradeAiLoading(true);
    setTradeAiMessage("");

    try {
      const status =
        await getAIAdvisorStatus();

      if (status.status === "unavailable") {
        setTradeAiAnalysis(null);
        setTradeAiMessage(
          "AI analysis unavailable. Deterministic trade score still active.",
        );
        return;
      }

      const aiPayload =
        buildTradeAIRequest(
          requestPayload,
          deterministicAnalysis,
        );
      const aiAnalysis =
        await requestTradeAIAnalysis(aiPayload);

      if (
        latestAnalysisRequestKey.current ===
        requestKey
      ) {
        setTradeAiAnalysis(aiAnalysis);
      }
    } catch (error) {
      console.error(error);

      if (
        latestAnalysisRequestKey.current ===
        requestKey
      ) {
        setTradeAiAnalysis(null);
        setTradeAiMessage(
          "AI analysis unavailable. Deterministic trade score still active.",
        );
      }
    } finally {
      if (
        latestAnalysisRequestKey.current ===
        requestKey
      ) {
        setIsTradeAiLoading(false);
      }
    }
  }

  function addPlayer(
    side: TradeSide,
    player: PlayerSearchResult,
  ) {
    const allSelectedPlayerIds = new Set([
      ...teamAPlayers.map(
        (selectedPlayer) =>
          selectedPlayer.gsis_id,
      ),
      ...teamBPlayers.map(
        (selectedPlayer) =>
          selectedPlayer.gsis_id,
      ),
    ]);

    if (
      allSelectedPlayerIds.has(player.gsis_id)
    ) {
      setAnalysisError(
        "That player is already included in the trade.",
      );
      return;
    }

    if (
      side === "TEAM_A" &&
      teamAPlayers.length >= MAX_PLAYERS_PER_SIDE
    ) {
      setAnalysisError(
        `You can add at most ${MAX_PLAYERS_PER_SIDE} players to each side.`,
      );
      return;
    }

    if (
      side === "TEAM_B" &&
      teamBPlayers.length >= MAX_PLAYERS_PER_SIDE
    ) {
      setAnalysisError(
        `You can add at most ${MAX_PLAYERS_PER_SIDE} players to each side.`,
      );
      return;
    }

    if (side === "TEAM_A") {
      setTeamAPlayers((currentPlayers) => [
        ...currentPlayers,
        player,
      ]);
    } else {
      setTeamBPlayers((currentPlayers) => [
        ...currentPlayers,
        player,
      ]);
    }

    clearAnalysis();
    setAnalysisError("");
  }

  function removePlayer(
    side: TradeSide,
    playerId: string,
  ) {
    if (side === "TEAM_A") {
      setTeamAPlayers((currentPlayers) =>
        currentPlayers.filter(
          (player) =>
            player.gsis_id !== playerId,
        ),
      );
    } else {
      setTeamBPlayers((currentPlayers) =>
        currentPlayers.filter(
          (player) =>
            player.gsis_id !== playerId,
        ),
      );
    }

    clearAnalysis();
  }

  function resetTrade() {
    setTeamAPlayers([]);
    setTeamBPlayers([]);
    clearAnalysis();
    setAnalysisError("");
  }

  return (
    <section className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="Trade Desk"
        title="Trade Analyzer"
        description="Build two trade packages and compare production-based fantasy value."
      />

      <div className="surface mt-6 p-5">
        <div className="grid gap-4 md:grid-cols-3">
          <SettingSelect
            label="Season"
            value={season.toString()}
            onChange={(value) => {
              setSeason(Number(value));
              clearAnalysis();
            }}
          >
            <option value="2025">2025</option>
            <option value="2026">2026</option>
          </SettingSelect>

          <SettingSelect
            label="Scoring format"
            value={scoringFormat}
            onChange={(value) => {
              setScoringFormat(
                value as ScoringFormat,
              );
              clearAnalysis();
            }}
          >
            <option value="ppr">PPR</option>
            <option value="standard">
              Standard
            </option>
          </SettingSelect>

          <div className="flex items-end">
            <button
              type="button"
              onClick={resetTrade}
              className="w-full rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100"
            >
              Reset trade
            </button>
          </div>
        </div>
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-[1fr_auto_1fr]">
        <TradePackage
          label="Team A - You Send"
          side="TEAM_A"
          players={teamAPlayers}
          onAddPlayer={addPlayer}
          onRemovePlayer={removePlayer}
        />

        <div className="flex items-center justify-center">
          <div className="rounded-lg bg-red-700 p-3 text-white shadow-sm shadow-red-900/20">
            <ArrowLeftRight size={24} />
          </div>
        </div>

        <TradePackage
          label="Team B - You Receive"
          side="TEAM_B"
          players={teamBPlayers}
          onAddPlayer={addPlayer}
          onRemovePlayer={removePlayer}
        />
      </div>

      {analysisError && (
        <div className="mt-5 border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          {analysisError}
        </div>
      )}

      <button
        type="button"
        disabled={!canAnalyze}
        onClick={analyzeTrade}
        className="mt-6 flex w-full items-center justify-center gap-3 rounded-lg bg-red-700 px-6 py-4 text-base font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
      >
        {isAnalyzing ? (
          <>
            <LoaderCircle
              size={20}
              className="animate-spin"
            />
            Analyzing Trade
          </>
        ) : (
          <>
            <TrendingUp size={20} />
            Analyze Trade
          </>
        )}
      </button>

      <TradeVerdict
        analysis={analysis}
        aiAnalysis={
          analysis?.ai_analysis ??
          tradeAiAnalysis
        }
        isAiLoading={isTradeAiLoading}
        aiMessage={tradeAiMessage}
      />
    </section>
  );
}

function TradePackage({
  label,
  side,
  players,
  onAddPlayer,
  onRemovePlayer,
}: {
  label: string;
  side: TradeSide;
  players: PlayerSearchResult[];
  onAddPlayer: (
    side: TradeSide,
    player: PlayerSearchResult,
  ) => void;
  onRemovePlayer: (
    side: TradeSide,
    playerId: string,
  ) => void;
}) {
  return (
    <div className="surface p-5">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-neutral-900 p-2 text-white">
          <Shield size={20} />
        </div>

        <div>
          <h2 className="text-lg font-black text-neutral-950">
            {label}
          </h2>

          <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
            {players.length} player
            {players.length === 1 ? "" : "s"}
          </p>
        </div>
      </div>

      <div className="mt-5">
        <PlayerSearch
          side={side}
          onSelect={onAddPlayer}
        />
      </div>

      {players.length === 0 ? (
        <div className="mt-5 rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-8 text-center text-sm font-semibold text-neutral-500">
          Search for a player and add them to
          this package.
        </div>
      ) : (
        <div className="mt-5 space-y-3">
          {players.map((player) => (
            <SelectedPlayerCard
              key={player.gsis_id}
              player={player}
              onRemove={() =>
                onRemovePlayer(
                  side,
                  player.gsis_id,
                )
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}

function PlayerSearch({
  side,
  onSelect,
}: {
  side: TradeSide;
  onSelect: (
    side: TradeSide,
    player: PlayerSearchResult,
  ) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<
    PlayerSearchResult[]
  >([]);
  const [isSearching, setIsSearching] =
    useState(false);
  const [searchError, setSearchError] =
    useState("");

  useEffect(() => {
    if (query.trim().length < 2) {
      return;
    }

    const controller = new AbortController();

    const timer = window.setTimeout(
      async () => {
        if (!API_BASE_URL) {
          setSearchError(
            "The API address is not configured.",
          );
          return;
        }

        setIsSearching(true);
        setSearchError("");

        try {
          const parameters =
            new URLSearchParams({
              search: query.trim(),
              page: "1",
              page_size: "8",
              season: "2025",
            });

          const response = await fetch(
            `${API_BASE_URL}/players?${parameters.toString()}`,
            {
              signal: controller.signal,
              cache: "no-store",
            },
          );

          if (!response.ok) {
            throw new Error(
              `Player search failed with status ${response.status}.`,
            );
          }

          const data: PaginatedPlayersResponse =
            await response.json();

          setResults(data.players);
        } catch (error) {
          if (
            error instanceof DOMException &&
            error.name === "AbortError"
          ) {
            return;
          }

          console.error(error);
          setResults([]);
          setSearchError(
            "Players could not be searched.",
          );
        } finally {
          setIsSearching(false);
        }
      },
      SEARCH_DELAY_MS,
    );

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  function updateQuery(value: string) {
    setQuery(value);

    if (value.trim().length < 2) {
      setResults([]);
      setSearchError("");
      setIsSearching(false);
    }
  }

  function choosePlayer(
    player: PlayerSearchResult,
  ) {
    onSelect(side, player);
    updateQuery("");
    setResults([]);
  }

  return (
    <div className="relative">
      <div className="relative">
        <Search
          size={18}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-neutral-500"
        />

        <input
          value={query}
          onChange={(event) =>
            updateQuery(event.target.value)
          }
          placeholder="Search players..."
          className="field-control px-4 py-3 pl-10 pr-10"
        />

        {isSearching && (
          <LoaderCircle
            size={17}
            className="absolute right-3 top-1/2 -translate-y-1/2 animate-spin text-red-700"
          />
        )}
      </div>

      {searchError && (
        <p className="mt-2 text-sm font-semibold text-red-700">
          {searchError}
        </p>
      )}

      {results.length > 0 && (
        <div className="absolute z-30 mt-2 max-h-80 w-full overflow-y-auto rounded-lg border border-neutral-200 bg-white shadow-xl">
          {results.map((player) => (
            <button
              key={player.gsis_id}
              type="button"
              onClick={() =>
                choosePlayer(player)
              }
              className="flex w-full items-center gap-3 border-b border-neutral-100 px-4 py-3 text-left transition last:border-b-0 hover:bg-neutral-50"
            >
              <PlayerAvatar
                name={player.display_name}
                headshot={player.headshot}
                size="sm"
              />

              <div className="min-w-0 flex-1">
                <p className="truncate font-black text-neutral-950">
                  {player.display_name}
                </p>

                <p className="mt-0.5 text-xs font-bold uppercase tracking-wide text-neutral-500">
                  {player.position ?? "NFL"}
                  {" / "}
                  {player.latest_team ??
                    "Free Agent"}
                </p>
                <div className="mt-2">
                  <ByeWeekBadge
                    byeWeek={player.bye_week}
                    showUnavailable
                  />
                </div>
              </div>

              <Plus
                size={18}
                className="text-red-700"
              />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function SelectedPlayerCard({
  player,
  onRemove,
}: {
  player: PlayerSearchResult;
  onRemove: () => void;
}) {
  return (
    <div className="flex items-center gap-3 rounded-lg border border-neutral-200 bg-white p-3">
      <PlayerAvatar
        name={player.display_name}
        headshot={player.headshot}
        size="sm"
      />

      <div className="min-w-0 flex-1">
        <p className="truncate font-black text-neutral-950">
          {player.display_name}
        </p>

        <p className="mt-0.5 text-xs font-bold uppercase tracking-wide text-neutral-500">
          {player.position ?? "NFL"}
          {" / "}
          {player.latest_team ?? "Free Agent"}
        </p>
        <div className="mt-2">
          <ByeWeekBadge
            byeWeek={player.bye_week}
            showUnavailable
          />
        </div>
      </div>

      <button
        type="button"
        onClick={onRemove}
        aria-label={`Remove ${player.display_name}`}
        className="rounded-lg p-2 text-neutral-400 transition hover:bg-red-50 hover:text-red-700"
      >
        <Trash2 size={18} />
      </button>
    </div>
  );
}

function TradeVerdict({
  analysis,
  aiAnalysis,
  isAiLoading,
  aiMessage,
}: {
  analysis: TradeAnalyzeResponse | null;
  aiAnalysis: AIAdvisorResponse | null;
  isAiLoading: boolean;
  aiMessage: string;
}) {
  if (!analysis) {
    return (
      <div className="mt-5 rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-red-700 p-2 text-white">
            <TrendingUp size={20} />
          </div>

          <h2 className="text-lg font-black text-white">
            Trade Verdict
          </h2>
        </div>

        <p className="mt-4 text-sm leading-6 text-neutral-300">
          Add players to both sides and analyze
          the trade to see package values,
          fairness, and the recommendation.
        </p>
      </div>
    );
  }

  const verdictDetails =
    getTradeVerdictDetails(analysis);
  const finalDecision =
    resolveFinalTradeDecision(
      analysis,
      aiAnalysis,
    );
  const deterministicReasons =
    getDeterministicReasons(analysis);

  return (
    <section className="mt-6 space-y-5">
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <div className="max-w-4xl">
          <p className="text-xs font-black uppercase tracking-widest text-red-300">
            Final Fantasy IQ Verdict
          </p>

          <h2 className="mt-2 text-3xl font-black">
            {formatTradeVerdict(
              finalDecision.verdict,
            )}
          </h2>

          <p className="mt-3 max-w-3xl leading-7 text-neutral-300">
            {finalDecision.summary}
          </p>

          <div className="mt-5 grid gap-3 text-sm sm:grid-cols-3">
            <VerdictDetail
              label="Algorithm Verdict"
              value={formatTradeVerdict(
                getAlgorithmVerdict(analysis),
              )}
            />
            <VerdictDetail
              label="AI Verdict"
              value={
                formatAIVerdict(
                  analysis,
                  aiAnalysis,
                )
              }
            />
            <VerdictDetail
              label="Final Source"
              value={
                finalDecision.source ===
                "ai_override"
                  ? "AI Override"
                  : "Fantasy IQ"
              }
            />
          </div>
        </div>
      </div>

      <WhyRecommendation
        reasons={
          finalDecision.source ===
          "ai_override"
            ? [
                finalDecision.summary,
                ...deterministicReasons,
              ].slice(0, 4)
            : deterministicReasons
        }
      />

      <RawValueSummary analysis={analysis} />

      <RosterImpactSummary
        impact={getRosterImpact(analysis)}
      />

      <TradeBalancePanel analysis={analysis} />

      <AIAnalysisCard
        title="Fantasy IQ AI Analysis"
        analysis={aiAnalysis}
        isLoading={isAiLoading}
        unavailableMessage={
          aiMessage ||
          "AI analysis unavailable. Deterministic trade score still active."
        }
      />

      <details className="surface p-5">
        <summary className="cursor-pointer text-sm font-black uppercase tracking-wide text-neutral-950">
          Technical Details
        </summary>

        <div className="mt-5 space-y-5">
          <div className="grid gap-5 lg:grid-cols-2">
            <TradeResultSide
              title="Team A"
              subtitle="You Send"
              result={analysis.team_a}
              favoured={
                analysis.winning_side === "TEAM_A"
              }
              highestPlayerIds={
                verdictDetails.highestPlayerIds
              }
            />

            <TradeResultSide
              title="Team B"
              subtitle="You Receive"
              result={analysis.team_b}
              favoured={
                analysis.winning_side === "TEAM_B"
              }
              highestPlayerIds={
                verdictDetails.highestPlayerIds
              }
            />
          </div>

          <ReplacementBaselines
            season={analysis.season}
            scoringFormat={analysis.scoring_format}
            replacementLevels={
              analysis.replacement_levels
            }
          />

          <CalculationExplanation />
        </div>
      </details>
    </section>
  );
}

function VerdictDetail({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-white/10 px-3 py-2">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-red-200">
        {label}
      </p>

      <p className="mt-1 font-bold leading-5 text-white">
        {value}
      </p>
    </div>
  );
}

function WhyRecommendation({
  reasons,
}: {
  reasons: string[];
}) {
  return (
    <section className="surface p-5">
      <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
        Why Fantasy IQ Recommends This
      </h3>
      <ul className="mt-3 space-y-2">
        {reasons.slice(0, 4).map((reason) => (
          <li
            key={reason}
            className="flex gap-2 text-sm leading-6 text-neutral-700"
          >
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-red-700" />
            <span>{reason}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function RawValueSummary({
  analysis,
}: {
  analysis: TradeAnalyzeResponse;
}) {
  const rawValueSent =
    getRawValueSent(analysis);
  const rawValueReceived =
    getRawValueReceived(analysis);
  const rawValueDelta =
    getRawValueDelta(analysis);
  const rawValueDeltaPercent =
    getRawValueDeltaPercent(analysis);

  return (
    <section className="surface p-5">
      <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
        Raw Trade Value
      </h3>
      <p className="mt-1 text-sm leading-6 text-neutral-600">
        Pure player-value math before roster fit.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-4">
        <SummaryMetric
          label="Team A - You Send"
          value={rawValueSent.toFixed(
            2,
          )}
        />
        <SummaryMetric
          label="Team B - You Receive"
          value={rawValueReceived.toFixed(
            2,
          )}
        />
        <SummaryMetric
          label="Raw Difference"
          value={formatSignedValue(
            rawValueDelta,
          )}
          tone={
            rawValueDelta >= 0
              ? "good"
              : "bad"
          }
        />
        <SummaryMetric
          label="Raw Difference %"
          value={`${formatSignedValue(
            rawValueDeltaPercent,
          )}%`}
          tone={
            rawValueDeltaPercent >= 0
              ? "good"
              : "bad"
          }
        />
      </div>
    </section>
  );
}

function RosterImpactSummary({
  impact,
}: {
  impact: TradeAnalyzeResponse["roster_impact"];
}) {
  return (
    <section className="surface p-5">
      <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
        Roster-Adjusted Impact
      </h3>
      <p className="mt-1 text-sm leading-6 text-neutral-600">
        Simulates your saved roster after the
        trade, including starter replacement
        and weighted bench depth.
      </p>

      {!impact.available ? (
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-semibold leading-6 text-amber-800">
          {impact.unavailable_reason ??
            "Roster-adjusted analysis is unavailable."}
        </div>
      ) : (
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <SummaryMetric
            label="Starter Impact"
            value={formatNullableSignedValue(
              impact.starter_impact,
            )}
            tone={getMetricTone(
              impact.starter_impact,
            )}
          />
          <SummaryMetric
            label="Replacement Adjustment"
            value={formatNullableSignedValue(
              impact.replacement_adjustment,
            )}
            tone={getMetricTone(
              impact.replacement_adjustment,
            )}
          />
          <SummaryMetric
            label="Depth Impact"
            value={formatNullableSignedValue(
              impact.depth_impact,
            )}
            tone={getMetricTone(
              impact.depth_impact,
            )}
          />
          <SummaryMetric
            label="Net Roster Impact"
            value={formatNullableSignedValue(
              impact.net_roster_impact,
            )}
            tone={getMetricTone(
              impact.net_roster_impact,
            )}
          />
        </div>
      )}
    </section>
  );
}

function TradeBalancePanel({
  analysis,
}: {
  analysis: TradeAnalyzeResponse;
}) {
  const tradeBalanceScore =
    getTradeBalanceScore(analysis);

  return (
    <section className="surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div className="max-w-2xl">
          <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
            Trade Balance
          </h3>
          <p className="mt-2 text-sm leading-6 text-neutral-600">
            Measures how close the raw values
            exchanged are. A balanced trade can
            still be bad for your roster.
          </p>
        </div>

        <div className="min-w-56 rounded-lg bg-neutral-50 p-4 text-neutral-950">
          <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
            Value Balance
          </p>
          <p className="mt-2 text-center text-4xl font-black text-red-700">
            {tradeBalanceScore.toFixed(
              1,
            )}
          </p>
          <p className="text-center text-sm font-bold text-neutral-500">
            out of 100
          </p>
          <FairnessMeter
            score={tradeBalanceScore}
          />
        </div>
      </div>
    </section>
  );
}

function SummaryMetric({
  label,
  value,
  tone = "neutral",
}: {
  label: string;
  value: string;
  tone?: "neutral" | "good" | "bad";
}) {
  return (
    <div
      className={[
        "rounded-lg border px-4 py-3",
        tone === "good"
          ? "border-emerald-200 bg-emerald-50"
          : tone === "bad"
          ? "border-red-200 bg-red-50"
          : "border-neutral-200 bg-neutral-50",
      ].join(" ")}
    >
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>
      <p
        className={[
          "mt-1 text-2xl font-black",
          tone === "good"
            ? "text-emerald-700"
            : tone === "bad"
            ? "text-red-700"
            : "text-neutral-950",
        ].join(" ")}
      >
        {value}
      </p>
    </div>
  );
}

function FairnessMeter({
  score,
}: {
  score: number;
}) {
  const clampedScore = Math.min(
    100,
    Math.max(0, score),
  );

  const classification =
    getFairnessClassification(
      clampedScore,
    );

  return (
    <div className="mt-4">
      <div className="flex items-center justify-between gap-3 text-xs font-black uppercase tracking-wide">
        <span className="text-neutral-500">
          {classification}
        </span>
        <span className="text-neutral-950">
          {clampedScore.toFixed(1)}
        </span>
      </div>

      <div
        className="mt-2 h-2.5 overflow-hidden rounded-full bg-neutral-200"
        role="progressbar"
        aria-label={`Trade fairness score is ${clampedScore.toFixed(
          1,
        )} out of 100, classified as ${classification}.`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={clampedScore}
      >
        <div
          className="h-full rounded-full bg-red-700"
          style={{
            width: `${clampedScore}%`,
          }}
        />
      </div>
    </div>
  );
}

function ReplacementBaselines({
  season,
  scoringFormat,
  replacementLevels,
}: {
  season: number;
  scoringFormat: string;
  replacementLevels: Record<string, number>;
}) {
  const positions = [
    "QB",
    "RB",
    "WR",
    "TE",
  ];

  return (
    <div className="surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
            Replacement Baselines
          </h3>

          <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-neutral-500">
            {season} /{" "}
            {formatScoringFormat(
              scoringFormat,
            )}
          </p>

          <p className="mt-2 flex max-w-2xl items-start gap-2 text-xs font-semibold leading-5 text-neutral-500">
            <Info
              size={14}
              className="mt-0.5 shrink-0 text-red-700"
              aria-hidden="true"
            />
            <span>
              Replacement level estimates the
              production typically available
              near the starting-lineup cutoff
              for each position.
            </span>
          </p>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {positions.map((position) => (
            <div
              key={position}
              className="min-w-20 rounded-lg bg-neutral-50 px-3 py-2 text-center"
            >
              <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
                {position}
              </p>

              <p className="mt-1 font-black text-neutral-950">
                {(
                  replacementLevels[
                    position
                  ] ?? 0
                ).toFixed(2)}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function CalculationExplanation() {
  return (
    <details className="surface p-5">
      <summary className="cursor-pointer text-sm font-black uppercase tracking-wide text-neutral-950">
        How Fantasy IQ Calculates Trade Value
      </summary>

      <div className="mt-4 space-y-3 text-sm leading-6 text-neutral-600">
        <p>
          This is a production-based redraft
          model. Fantasy IQ starts with each
          player&apos;s fantasy points per game,
          compares that production to the
          positional replacement level, and
          converts value over replacement into
          trade value.
        </p>

        <p>
          The model adjusts that value for
          reliability based on games played,
          adds workload value from attempts,
          carries, or targets, and applies an
          elite-player premium when a player
          creates a large advantage over
          replacement. Package totals drive
          the recommendation, winning side,
          and fairness score.
        </p>

        <p className="font-bold text-neutral-700">
          This tool is decision support, not a
          guarantee. It does not yet include
          injuries, future projections,
          league-specific roster needs, or
          market sentiment.
        </p>
      </div>
    </details>
  );
}

function TradeResultSide({
  title,
  subtitle,
  result,
  favoured,
  highestPlayerIds,
}: {
  title: string;
  subtitle: string;
  result: TradeAnalyzeResponse["team_a"];
  favoured: boolean;
  highestPlayerIds: Set<string>;
}) {
  return (
    <div
      className={[
        "surface overflow-hidden",
        favoured
          ? "border-red-300 ring-1 ring-red-200"
          : "",
      ].join(" ")}
    >
      <header className="flex items-center justify-between border-b border-neutral-100 px-5 py-4">
        <div>
          <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
            {title}
          </p>
          <p className="mt-1 text-sm font-black uppercase tracking-wide text-red-700">
            {subtitle}
          </p>

          <p className="mt-1 text-3xl font-black text-neutral-950">
            {result.total_value.toFixed(2)}
          </p>
        </div>

        {favoured && (
          <span className="bg-red-700 px-3 py-2 text-xs font-black uppercase tracking-wide text-white">
            Favoured
          </span>
        )}
      </header>

      <div className="divide-y divide-neutral-100">
        {result.players.map((playerValue) => (
          <TradeValueRow
            key={
              playerValue.player.player_id
            }
            playerValue={playerValue}
            isHighestValuePlayer={highestPlayerIds.has(
              playerValue.player.player_id,
            )}
          />
        ))}
      </div>
    </div>
  );
}

function TradeValueRow({
  playerValue,
  isHighestValuePlayer,
}: {
  playerValue: TradePlayerValue;
  isHighestValuePlayer: boolean;
}) {
  const vorDisplay = formatVorValue(
    playerValue.value_over_replacement,
  );

  return (
    <article className="px-5 py-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-black text-neutral-950">
              {playerValue.player.display_name}
            </p>

            {isHighestValuePlayer && (
              <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide text-white ring-2 ring-emerald-200">
                <Award
                  size={12}
                  aria-hidden="true"
                />
                Highest Value Player
              </span>
            )}
          </div>

          <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
            {playerValue.player.position ??
              "NFL"}
            {" / "}
            {playerValue.player.latest_team ??
              "Free Agent"}
          </p>
          <div className="mt-2">
            <ByeWeekBadge
              byeWeek={playerValue.player.bye_week}
              showUnavailable
            />
          </div>
        </div>

        <div className="shrink-0 sm:text-right">
          <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
            Trade Value
          </p>

          <p className="mt-1 text-2xl font-black text-red-700">
            {playerValue.trade_value.toFixed(
              2,
            )}
          </p>

          <p
            className={[
              "mt-1 text-xs font-black uppercase tracking-wide",
              vorDisplay.className,
            ].join(" ")}
          >
            VOR {vorDisplay.text}
          </p>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
        <ValueMetric
          label="FPPG"
          value={playerValue.base_value}
        />

        <ValueMetric
          label="Replacement"
          value={
            playerValue.replacement_level
          }
        />

        <ValueMetric
          label="Reliability"
          value={
            playerValue.reliability_multiplier
          }
        />
      </div>

      {(playerValue.workload_bonus > 0 ||
        playerValue.elite_player_premium >
          0) && (
        <div className="mt-3 flex flex-wrap gap-2">
          <ValueAdjustment
            label="Workload Bonus"
            value={
              playerValue.workload_bonus
            }
          />

          <ValueAdjustment
            label="Elite Premium"
            value={
              playerValue.elite_player_premium
            }
          />
        </div>
      )}

      <p className="mt-3 text-sm leading-6 text-neutral-600">
        {playerValue.explanation}
      </p>
    </article>
  );
}

function ValueMetric({
  label,
  value,
}: {
  label: string;
  value: number | string;
}) {
  const displayValue =
    typeof value === "number"
      ? value.toFixed(2)
      : value;

  return (
    <div className="rounded-lg bg-neutral-50 px-3 py-2">
      <p className="font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>

      <p className="mt-1 font-black text-neutral-950">
        {displayValue}
      </p>
    </div>
  );
}

function ValueAdjustment({
  label,
  value,
}: {
  label: string;
  value: number;
}) {
  if (value === 0) {
    return null;
  }

  return (
    <div className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-black text-neutral-700">
      <span className="uppercase tracking-wide text-neutral-500">
        {label}
      </span>
      <span className="ml-2 text-neutral-950">
        {formatSignedValue(value)}
      </span>
    </div>
  );
}

function SettingSelect({
  label,
  value,
  onChange,
  children,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: React.ReactNode;
}) {
  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>

      <select
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
        className="field-control px-4 py-3 font-semibold"
      >
        {children}
      </select>
    </div>
  );
}

function resolveFinalTradeDecision(
  analysis: TradeAnalyzeResponse,
  aiAnalysis: AIAdvisorResponse | null,
) {
  const metadata =
    aiAnalysis?.decision_metadata;
  const finalAction =
    analysis.final_action ??
    tradeVerdictToAction(
      analysis.final_verdict ??
        metadata?.final_verdict ??
        getAlgorithmVerdict(analysis),
    );
  const finalVerdict =
    analysis.final_verdict ??
    metadata?.final_verdict ??
    getAlgorithmVerdict(analysis);
  const finalSource =
    analysis.final_verdict_source ??
    metadata?.final_verdict_source ??
    "algorithm";

  if (
    finalSource === "ai_override" &&
    finalAction
  ) {
    return {
      action: finalAction,
      verdict: finalVerdict,
      source: "ai_override" as const,
      summary: cleanAIText(
        analysis.final_summary ??
          analysis.summary,
      ),
    };
  }

  return {
    action: finalAction,
    verdict: finalVerdict,
    source: "algorithm" as const,
    summary:
      analysis.final_summary ??
      analysis.summary,
  };
}

function tradeVerdictToAction(
  verdict: TradeAlgorithmVerdict,
) {
  if (
    verdict === "ACCEPT" ||
    verdict === "LEAN_ACCEPT"
  ) {
    return "accept" as const;
  }

  if (
    verdict === "REJECT" ||
    verdict === "LEAN_REJECT"
  ) {
    return "reject" as const;
  }

  return "hold" as const;
}

function tradeActionToVerdict(
  action: "accept" | "reject" | "hold",
): TradeAlgorithmVerdict {
  if (action === "accept") {
    return "ACCEPT" as const;
  }

  if (action === "reject") {
    return "REJECT" as const;
  }

  return "NEUTRAL" as const;
}

function algorithmTradeAction(
  winningSide: TradeAnalyzeResponse["winning_side"],
) {
  if (winningSide === "TEAM_B") {
    return "accept" as const;
  }

  if (winningSide === "TEAM_A") {
    return "reject" as const;
  }

  return "hold" as const;
}

function formatTradeVerdict(
  verdict?: TradeAlgorithmVerdict | null,
) {
  const safeVerdict = verdict ?? "NEUTRAL";

  return safeVerdict
    .replace("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase(),
    );
}

function formatAIVerdict(
  analysis: TradeAnalyzeResponse,
  aiAnalysis: AIAdvisorResponse | null,
) {
  const aiVerdict =
    analysis.ai_verdict ??
    aiAnalysis?.decision_metadata
      ?.ai_verdict;

  if (!aiAnalysis && !aiVerdict) {
    return "Unavailable";
  }

  if (!aiVerdict) {
    return "Uncertain";
  }

  const agreement =
    analysis.ai_agreement ??
    aiAnalysis?.decision_metadata
      ?.ai_agreement;

  const suffix =
    agreement === "agree"
      ? " - Agrees"
      : agreement === "disagree"
      ? analysis.ai_override_applied ||
        aiAnalysis?.decision_metadata
          ?.ai_override_applied
        ? " - Override"
        : " - Low Confidence"
      : agreement === "uncertain"
      ? " - Uncertain"
      : "";

  return `${formatTradeVerdict(
    aiVerdict,
  )}${suffix}`;
}

function getTradeVerdictDetails(
  analysis: TradeAnalyzeResponse,
) {
  const allPlayers = [
    ...analysis.team_a.players,
    ...analysis.team_b.players,
  ];

  const highestTradeValue = Math.max(
    ...allPlayers.map(
      (playerValue) =>
        playerValue.trade_value,
    ),
  );

  const highestPlayers = allPlayers.filter(
    (playerValue) =>
      playerValue.trade_value ===
      highestTradeValue,
  );

  const highestPlayerIds = new Set(
    highestPlayers.map(
      (playerValue) =>
        playerValue.player.player_id,
    ),
  );
  const receiveDifference = roundToTwo(
    analysis.team_b.total_value -
      analysis.team_a.total_value,
  );
  const highestPlayerSide =
    getHighestPlayerSideLabel(
      highestPlayers,
      analysis,
    );

  return {
    valueDifferenceLabel:
      formatValueDifferenceLabel(analysis),
    favouredSideLabel: formatWinningSide(
      analysis.winning_side,
    ),
    highestPlayerLabel: `${formatPlayerList(
      highestPlayers,
    )} - ${highestTradeValue.toFixed(2)}`,
    packageSizeLabel: `${formatPlayerCount(
      analysis.team_a.players.length,
    )} vs. ${formatPlayerCount(
      analysis.team_b.players.length,
    )}`,
    reasoning: [
      `Team A is the side you send away; Team B is the side you receive.`,
      buildValueGapReason(
        receiveDifference,
        analysis,
      ),
      `Fairness score is ${analysis.fairness_score.toFixed(
        1,
      )}/100, which reads as ${getFairnessClassification(
        analysis.fairness_score,
      ).toLowerCase()}.`,
      `${formatPlayerList(
        highestPlayers,
      )} is the highest-value player in the deal at ${highestTradeValue.toFixed(
        2,
      )}, and that value sits on ${highestPlayerSide}.`,
      `Package size is ${formatPlayerCount(
        analysis.team_a.players.length,
      )} sent for ${formatPlayerCount(
        analysis.team_b.players.length,
      )} received, so depth versus star value matters here.`,
    ],
    highestPlayerIds,
  };
}

function buildValueGapReason(
  receiveDifference: number,
  analysis: TradeAnalyzeResponse,
) {
  if (receiveDifference === 0) {
    return `Team B (You Receive) and Team A (You Send) are even at ${analysis.team_b.total_value.toFixed(
      2,
    )} total value.`;
  }

  if (receiveDifference > 0) {
    return `Team B (You Receive) is ahead by ${receiveDifference.toFixed(
      2,
    )} total value: ${analysis.team_b.total_value.toFixed(
      2,
    )} versus Team A at ${analysis.team_a.total_value.toFixed(
      2,
    )}.`;
  }

  return `Team A (You Send) is ahead by ${Math.abs(
    receiveDifference,
  ).toFixed(
    2,
  )} total value: ${analysis.team_a.total_value.toFixed(
    2,
  )} versus Team B at ${analysis.team_b.total_value.toFixed(
    2,
  )}.`;
}

function getHighestPlayerSideLabel(
  highestPlayers: TradePlayerValue[],
  analysis: TradeAnalyzeResponse,
) {
  const teamAIds = new Set(
    analysis.team_a.players.map(
      (playerValue) =>
        playerValue.player.player_id,
    ),
  );
  const hasTeamAPlayer = highestPlayers.some(
    (playerValue) =>
      teamAIds.has(
        playerValue.player.player_id,
      ),
  );
  const hasTeamBPlayer = highestPlayers.some(
    (playerValue) =>
      !teamAIds.has(
        playerValue.player.player_id,
      ),
  );

  if (hasTeamAPlayer && hasTeamBPlayer) {
    return "both sides";
  }

  return hasTeamAPlayer
    ? "Team A (You Send)"
    : "Team B (You Receive)";
}

function formatValueDifferenceLabel(
  analysis: TradeAnalyzeResponse,
) {
  const receiveDifference = roundToTwo(
    analysis.team_b.total_value -
      analysis.team_a.total_value,
  );

  if (receiveDifference === 0) {
    return "You Receive is even with You Send.";
  }

  const favouredPackage =
    receiveDifference > 0
      ? "You Receive"
      : "You Send";

  return `You Receive is ${formatSignedValue(
    receiveDifference,
  )} versus You Send; ${favouredPackage} has the additional calculated value.`;
}

function formatPlayerList(
  playerValues: TradePlayerValue[],
) {
  const names = playerValues.map(
    (playerValue) =>
      playerValue.player.display_name,
  );

  if (names.length <= 2) {
    return names.join(" and ");
  }

  return `${names
    .slice(0, -1)
    .join(", ")}, and ${
    names[names.length - 1]
  }`;
}

function formatPlayerCount(count: number) {
  return `${count} player${
    count === 1 ? "" : "s"
  }`;
}

function formatWinningSide(
  winningSide: TradeAnalyzeResponse["winning_side"],
) {
  const labels: Record<
    TradeAnalyzeResponse["winning_side"],
    string
  > = {
    TEAM_A: "You Send",
    TEAM_B: "You Receive",
    EVEN: "Even",
  };

  return labels[winningSide];
}

function getRawValueSent(
  analysis: TradeAnalyzeResponse,
) {
  return (
    analysis.raw_value_sent ??
    analysis.team_a.total_value
  );
}

function getRawValueReceived(
  analysis: TradeAnalyzeResponse,
) {
  return (
    analysis.raw_value_received ??
    analysis.team_b.total_value
  );
}

function getRawValueDelta(
  analysis: TradeAnalyzeResponse,
) {
  return (
    analysis.raw_value_delta ??
    roundToTwo(
      getRawValueReceived(analysis) -
        getRawValueSent(analysis),
    )
  );
}

function getRawValueDeltaPercent(
  analysis: TradeAnalyzeResponse,
) {
  if (
    typeof analysis.raw_value_delta_percent ===
    "number"
  ) {
    return analysis.raw_value_delta_percent;
  }

  const sentValue = getRawValueSent(analysis);

  return sentValue
    ? Math.round(
        (getRawValueDelta(analysis) /
          sentValue) *
          1000,
      ) / 10
    : 0;
}

function getTradeBalanceScore(
  analysis: TradeAnalyzeResponse,
) {
  return (
    analysis.trade_balance_score ??
    analysis.fairness_score
  );
}

function getAlgorithmVerdict(
  analysis: TradeAnalyzeResponse,
): TradeAlgorithmVerdict {
  if (analysis.algorithm_verdict) {
    return analysis.algorithm_verdict;
  }

  if (analysis.algorithm_action) {
    return tradeActionToVerdict(
      analysis.algorithm_action,
    );
  }

  if (analysis.final_action) {
    return tradeActionToVerdict(
      analysis.final_action,
    );
  }

  return tradeActionToVerdict(
    algorithmTradeAction(
      analysis.winning_side,
    ),
  );
}

function getRosterImpact(
  analysis: TradeAnalyzeResponse,
): TradeAnalyzeResponse["roster_impact"] {
  return (
    analysis.roster_impact ?? {
      available: false,
      unavailable_reason:
        "Roster-adjusted analysis is unavailable for this older trade response. Re-analyze after the backend reloads.",
      raw_value_delta:
        getRawValueDelta(analysis),
      replacement_adjustment: null,
      starter_impact: null,
      position_need_adjustment: null,
      depth_impact: null,
      net_roster_impact: null,
      pre_trade_starter_value: null,
      post_trade_starter_value: null,
      pre_trade_depth_value: null,
      post_trade_depth_value: null,
    }
  );
}

function getDeterministicReasons(
  analysis: TradeAnalyzeResponse,
) {
  if (
    analysis.deterministic_reasons?.length
  ) {
    return analysis.deterministic_reasons;
  }

  return [
    `Team A is the side you send away; Team B is the side you receive.`,
    getRawValueDelta(analysis) >= 0
      ? `You gain ${formatSignedValue(
          getRawValueDelta(analysis),
        )} in raw player value.`
      : `You lose ${formatSignedValue(
          getRawValueDelta(analysis),
        )} in raw player value.`,
    `Trade balance is ${getTradeBalanceScore(
      analysis,
    ).toFixed(
      1,
    )}/100, which measures raw value balance only.`,
  ];
}

function getFairnessClassification(
  score: number,
) {
  if (score >= 90) {
    return "Very Balanced";
  }

  if (score >= 75) {
    return "Reasonably Balanced";
  }

  if (score >= 55) {
    return "Uneven";
  }

  return "Very Uneven";
}

function formatVorValue(value: number) {
  const formattedValue =
    formatSignedValue(value);

  if (value >= -0.25 && value <= 0.25) {
    return {
      text: formattedValue,
      className: "text-neutral-500",
    };
  }

  if (value > 0.25) {
    return {
      text: formattedValue,
      className: "text-emerald-700",
    };
  }

  return {
    text: formattedValue,
    className: "text-red-700",
  };
}

function formatScoringFormat(
  scoringFormat: string,
) {
  if (scoringFormat.toLowerCase() === "ppr") {
    return "PPR";
  }

  return "Standard";
}

function formatSignedValue(value: number) {
  const roundedValue = roundToTwo(value);
  const formattedValue =
    roundedValue.toFixed(2);

  return roundedValue > 0
    ? `+${formattedValue}`
    : formattedValue;
}

function formatNullableSignedValue(
  value: number | null,
) {
  return typeof value === "number"
    ? formatSignedValue(value)
    : "-";
}

function getMetricTone(
  value: number | null,
): "neutral" | "good" | "bad" {
  if (typeof value !== "number") {
    return "neutral";
  }

  if (value > 0.25) {
    return "good";
  }

  if (value < -0.25) {
    return "bad";
  }

  return "neutral";
}

function roundToTwo(value: number) {
  return Math.round(value * 100) / 100;
}

function readCurrentTeamId() {
  if (typeof window === "undefined") {
    return null;
  }

  const storedTeamId =
    window.localStorage.getItem(
      CURRENT_TEAM_STORAGE_KEY,
    );

  if (!storedTeamId) {
    return null;
  }

  const parsedTeamId = Number.parseInt(
    storedTeamId,
    10,
  );

  return Number.isFinite(parsedTeamId)
    ? parsedTeamId
    : null;
}

function buildTradeAIRequest(
  requestPayload: TradeAnalyzeRequest,
  analysis: TradeAnalyzeResponse,
): AITradeAnalysisRequest {
  return {
    league_id: requestPayload.league_id ?? 0,
    season: analysis.season,
    week: requestPayload.week ?? 1,
    scoring_format: analysis.scoring_format,
    giving_player_ids:
      requestPayload.team_a_player_ids,
    receiving_player_ids:
      requestPayload.team_b_player_ids,
    algorithm_analysis: {
      value_difference:
        analysis.value_difference,
      raw_value_sent:
        getRawValueSent(analysis),
      raw_value_received:
        getRawValueReceived(analysis),
      raw_value_delta:
        getRawValueDelta(analysis),
      raw_value_delta_percent:
        getRawValueDeltaPercent(analysis),
      trade_balance_score:
        getTradeBalanceScore(analysis),
      trade_balance_label:
        analysis.trade_balance_label ??
        getFairnessClassification(
          getTradeBalanceScore(analysis),
        ),
      roster_impact:
        getRosterImpact(analysis),
      algorithm_verdict:
        getAlgorithmVerdict(analysis),
      algorithm_action:
        analysis.algorithm_action ??
        algorithmTradeAction(
          analysis.winning_side,
        ),
      deterministic_reasons:
        getDeterministicReasons(analysis),
      recommendation:
        analysis.recommendation,
      winning_side: analysis.winning_side,
      summary: analysis.summary,
      side_labels: {
        team_a: "You Send",
        team_b: "You Receive",
      },
      team_a_total_value:
        analysis.team_a.total_value,
      team_b_total_value:
        analysis.team_b.total_value,
      team_a_players: analysis.team_a.players.map(
        compactTradePlayer,
      ),
      team_b_players: analysis.team_b.players.map(
        compactTradePlayer,
      ),
    },
    team_context:
      requestPayload.team_context ?? {
        availability:
          "No selected team or league context in Trade Analyzer UI.",
      },
  };
}

function compactTradePlayer(
  playerValue: TradePlayerValue,
) {
  return {
    player_id: playerValue.player.player_id,
    display_name:
      playerValue.player.display_name,
    position: playerValue.player.position,
    team: playerValue.player.latest_team,
    games_played:
      playerValue.player.games_played,
    fantasy_points_per_game:
      playerValue.player
        .fantasy_points_per_game,
    trade_value: playerValue.trade_value,
    base_value: playerValue.base_value,
    replacement_level:
      playerValue.replacement_level,
    value_over_replacement:
      playerValue.value_over_replacement,
    workload_bonus:
      playerValue.workload_bonus,
    elite_player_premium:
      playerValue.elite_player_premium,
  };
}
