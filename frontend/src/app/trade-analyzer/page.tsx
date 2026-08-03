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

import PlayerAvatar from "@/components/player-avatar";
import { PageHeader } from "@/components/platform-ui";
import type {
  PaginatedPlayersResponse,
  PlayerSearchResult,
} from "@/types/player";
import type {
  ScoringFormat,
  TradeAnalyzeRequest,
  TradeAnalyzeResponse,
  TradePlayerValue,
} from "@/types/trade-analyzer";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

const SEARCH_DELAY_MS = 300;
const MAX_PLAYERS_PER_SIDE = 10;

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
          label="You Send"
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
          label="You Receive"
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

      <TradeVerdict analysis={analysis} />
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
}: {
  analysis: TradeAnalyzeResponse | null;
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

  return (
    <section className="mt-6 space-y-5">
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-3xl">
            <p className="text-xs font-black uppercase tracking-widest text-red-300">
              Trade Verdict
            </p>

            <h2 className="mt-2 text-3xl font-black">
              {formatRecommendation(
                analysis.recommendation,
              )}
            </h2>

            <p className="mt-3 max-w-3xl leading-7 text-neutral-300">
              {analysis.summary}
            </p>

            <div className="mt-5 grid gap-3 text-sm sm:grid-cols-2">
              <VerdictDetail
                label="Value Difference"
                value={
                  verdictDetails.valueDifferenceLabel
                }
              />

              <VerdictDetail
                label="Favoured Side"
                value={
                  verdictDetails.favouredSideLabel
                }
              />

              <VerdictDetail
                label="Highest-Value Player"
                value={
                  verdictDetails.highestPlayerLabel
                }
              />

              <VerdictDetail
                label="Package Size"
                value={
                  verdictDetails.packageSizeLabel
                }
              />
            </div>
          </div>

          <div className="min-w-56 rounded-lg bg-white p-4 text-neutral-950">
            <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
              Fairness Score
            </p>

            <p className="mt-2 text-center text-4xl font-black text-red-700">
              {analysis.fairness_score.toFixed(
                1,
              )}
            </p>

            <p className="text-center text-sm font-bold text-neutral-500">
              out of 100
            </p>

            <FairnessMeter
              score={
                analysis.fairness_score
              }
            />
          </div>
        </div>
      </div>

      <ReplacementBaselines
        season={analysis.season}
        scoringFormat={analysis.scoring_format}
        replacementLevels={
          analysis.replacement_levels
        }
      />

      <CalculationExplanation />

      <div className="grid gap-5 lg:grid-cols-2">
        <TradeResultSide
          title="You Send"
          result={analysis.team_a}
          favoured={
            analysis.winning_side === "TEAM_A"
          }
          highestPlayerIds={
            verdictDetails.highestPlayerIds
          }
        />

        <TradeResultSide
          title="You Receive"
          result={analysis.team_b}
          favoured={
            analysis.winning_side === "TEAM_B"
          }
          highestPlayerIds={
            verdictDetails.highestPlayerIds
          }
        />
      </div>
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
  result,
  favoured,
  highestPlayerIds,
}: {
  title: string;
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
              <span className="inline-flex items-center gap-1 rounded-lg bg-red-700 px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide text-white">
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

function formatRecommendation(
  recommendation: TradeAnalyzeResponse["recommendation"],
) {
  const labels: Record<
    TradeAnalyzeResponse["recommendation"],
    string
  > = {
    STRONGLY_FAVOURS_TEAM_A:
      "Strongly Favours You Send",
    SLIGHTLY_FAVOURS_TEAM_A:
      "Slightly Favours You Send",
    FAIR: "Fair Trade",
    SLIGHTLY_FAVOURS_TEAM_B:
      "Slightly Favours You Receive",
    STRONGLY_FAVOURS_TEAM_B:
      "Strongly Favours You Receive",
  };

  return labels[recommendation];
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
    highestPlayerIds,
  };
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

function roundToTwo(value: number) {
  return Math.round(value * 100) / 100;
}
