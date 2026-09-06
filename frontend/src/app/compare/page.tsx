"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowRight, LoaderCircle } from "lucide-react";

import PlayerAvatar from "@/components/player-avatar";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import PlayerAutocomplete, {
  AutocompletePlayer,
} from "@/components/player-autocomplete";
import { PageHeader, SectionHeader } from "@/components/platform-ui";
import { TeamBadge } from "@/components/team-identity";
import type { SeasonSummary } from "@/types/api";

type Player = AutocompletePlayer;

type PlayerSlot = "first" | "second";

type ComparisonMetric = {
  label: string;
  firstValue: number;
  secondValue: number;
  format?: "integer" | "decimal";
  lowerIsBetter?: boolean;
};

type ComparisonMetricGroup = {
  title: string;
  metrics: ComparisonMetric[];
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;

export default function ComparePage() {
  const [firstPlayer, setFirstPlayer] = useState<Player | null>(null);
  const [secondPlayer, setSecondPlayer] = useState<Player | null>(null);

  const [firstSummary, setFirstSummary] =
    useState<SeasonSummary | null>(null);

  const [secondSummary, setSecondSummary] =
    useState<SeasonSummary | null>(null);

  const [isComparing, setIsComparing] = useState(false);
  const [comparisonError, setComparisonError] = useState("");
  const activeComparisonId = useRef(0);
  const comparisonInFlight = useRef(false);

  async function comparePlayers() {
    if (comparisonInFlight.current) {
      return;
    }

    if (!firstPlayer || !secondPlayer) {
      setComparisonError("Select two players before comparing.");
      return;
    }

    if (firstPlayer.gsis_id === secondPlayer.gsis_id) {
      setComparisonError("Select two different players.");
      return;
    }

    if (!API_BASE_URL) {
      setComparisonError("The frontend API address is not configured.");
      return;
    }

    const selectedFirstPlayer = firstPlayer;
    const selectedSecondPlayer = secondPlayer;
    const comparisonId = activeComparisonId.current + 1;

    activeComparisonId.current = comparisonId;
    comparisonInFlight.current = true;
    setIsComparing(true);
    setComparisonError("");
    setFirstSummary(null);
    setSecondSummary(null);

    try {
      const parameters = new URLSearchParams({
        season: ACTIVE_SEASON.toString(),
        season_type: "REG",
        scoring_format: "ppr",
      });

      const [firstResponse, secondResponse] = await Promise.all([
        fetch(
          `${API_BASE_URL}/players/${encodeURIComponent(
            selectedFirstPlayer.gsis_id,
          )}/season-summary?${parameters.toString()}`,
        ),
        fetch(
          `${API_BASE_URL}/players/${encodeURIComponent(
            selectedSecondPlayer.gsis_id,
          )}/season-summary?${parameters.toString()}`,
        ),
      ]);

      if (!firstResponse.ok) {
        throw new Error(
          `${selectedFirstPlayer.display_name} summary failed with status ${firstResponse.status}.`,
        );
      }

      if (!secondResponse.ok) {
        throw new Error(
          `${selectedSecondPlayer.display_name} summary failed with status ${secondResponse.status}.`,
        );
      }

      const [firstData, secondData]: [
        SeasonSummary,
        SeasonSummary,
      ] = await Promise.all([
        firstResponse.json(),
        secondResponse.json(),
      ]);

      if (activeComparisonId.current !== comparisonId) {
        return;
      }

      setFirstSummary(firstData);
      setSecondSummary(secondData);
    } catch (requestError) {
      console.error(requestError);

      if (activeComparisonId.current === comparisonId) {
        setComparisonError(
          "The comparison could not be loaded. Make sure FastAPI is running and both players have 2025 statistics.",
        );
      }
    } finally {
      if (activeComparisonId.current === comparisonId) {
        comparisonInFlight.current = false;
        setIsComparing(false);
      }
    }
  }

  function clearPlayer(slot: PlayerSlot) {
    if (comparisonInFlight.current) {
      return;
    }

    if (slot === "first") {
      setFirstPlayer(null);
      setFirstSummary(null);
    } else {
      setSecondPlayer(null);
      setSecondSummary(null);
    }

    setComparisonError("");
  }

  const comparisonMetricGroups: ComparisonMetricGroup[] =
    firstSummary && secondSummary
      ? [
          {
            title: "Fantasy",
            metrics: [
              {
                label: "PPR Fantasy Points",
                firstValue: firstSummary.total_fantasy_points,
                secondValue: secondSummary.total_fantasy_points,
                format: "decimal",
              },
              {
                label: "Fantasy Points/Game",
                firstValue: firstSummary.fantasy_points_per_game,
                secondValue: secondSummary.fantasy_points_per_game,
                format: "decimal",
              },
              {
                label: "Games Played",
                firstValue: firstSummary.games_played,
                secondValue: secondSummary.games_played,
              },
            ],
          },
          {
            title: "Passing",
            metrics: [
              {
                label: "Passing Yards",
                firstValue: firstSummary.passing_yards,
                secondValue: secondSummary.passing_yards,
              },
              {
                label: "Passing Touchdowns",
                firstValue: firstSummary.passing_tds,
                secondValue: secondSummary.passing_tds,
              },
              {
                label: "Interceptions",
                firstValue: firstSummary.passing_interceptions,
                secondValue: secondSummary.passing_interceptions,
                lowerIsBetter: true,
              },
            ],
          },
          {
            title: "Rushing",
            metrics: [
              {
                label: "Carries",
                firstValue: firstSummary.carries,
                secondValue: secondSummary.carries,
              },
              {
                label: "Rushing Yards",
                firstValue: firstSummary.rushing_yards,
                secondValue: secondSummary.rushing_yards,
              },
              {
                label: "Rushing Touchdowns",
                firstValue: firstSummary.rushing_tds,
                secondValue: secondSummary.rushing_tds,
              },
            ],
          },
          {
            title: "Receiving",
            metrics: [
              {
                label: "Targets",
                firstValue: firstSummary.targets,
                secondValue: secondSummary.targets,
              },
              {
                label: "Receptions",
                firstValue: firstSummary.receptions,
                secondValue: secondSummary.receptions,
              },
              {
                label: "Receiving Yards",
                firstValue: firstSummary.receiving_yards,
                secondValue: secondSummary.receiving_yards,
              },
              {
                label: "Receiving Touchdowns",
                firstValue: firstSummary.receiving_tds,
                secondValue: secondSummary.receiving_tds,
              },
            ],
          },
        ]
      : [];

  return (
    <section className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="Decision Tools"
        title="Player Comparison"
        description="Start typing two player names and compare their 2025 regular-season fantasy, passing, rushing, and receiving production."
      />

      <div className="mt-5 grid gap-5 lg:grid-cols-[1fr_auto_1fr] lg:items-start">
        <PlayerSelector
          title="Player One"
          selectedPlayer={firstPlayer}
          disabled={isComparing}
          onSelect={(player) => {
            if (comparisonInFlight.current) {
              return;
            }

            if (player.gsis_id === secondPlayer?.gsis_id) {
              setComparisonError("Select two different players.");
              return;
            }

            setFirstPlayer(player);
            setFirstSummary(null);
            setComparisonError("");
          }}
          onClear={() => clearPlayer("first")}
        />

        <div className="hidden h-full items-center justify-center lg:flex">
          <div className="mt-28 rounded-full bg-neutral-900 px-4 py-3 font-black text-white shadow-sm">
            VS
          </div>
        </div>

        <PlayerSelector
          title="Player Two"
          selectedPlayer={secondPlayer}
          disabled={isComparing}
          onSelect={(player) => {
            if (comparisonInFlight.current) {
              return;
            }

            if (player.gsis_id === firstPlayer?.gsis_id) {
              setComparisonError("Select two different players.");
              return;
            }

            setSecondPlayer(player);
            setSecondSummary(null);
            setComparisonError("");
          }}
          onClear={() => clearPlayer("second")}
        />
      </div>

      <button
        type="button"
        onClick={comparePlayers}
        disabled={!firstPlayer || !secondPlayer || isComparing}
        className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-6 py-4 font-black uppercase tracking-wide text-white shadow-sm shadow-red-900/20 transition hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isComparing ? (
          <>
            <LoaderCircle className="animate-spin" size={20} />
            Comparing players...
          </>
        ) : (
          <>
            Compare Players
            <ArrowRight size={20} />
          </>
        )}
      </button>

      {comparisonError && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-5 font-semibold text-red-700 shadow-sm">
          {comparisonError}
        </div>
      )}

      {firstSummary && secondSummary && (
        <div className="surface mt-6 overflow-hidden">
          <div className="grid grid-cols-[1fr_auto_1fr] items-center bg-neutral-900 px-4 py-7 text-white sm:px-8">
            <ComparisonPlayerHeader
              player={firstPlayer}
              summary={firstSummary}
              align="left"
            />

            <div className="px-3 text-center text-sm font-black text-red-300">
              VS
            </div>

            <ComparisonPlayerHeader
              player={secondPlayer}
              summary={secondSummary}
              align="right"
            />
          </div>

          <div className="border-b border-neutral-100">
            <SectionHeader
              eyebrow={`${ACTIVE_SEASON} regular season`}
              title="Statistical Comparison"
            />
          </div>

          <div>
            {comparisonMetricGroups.map((group) => (
              <div key={group.title}>
                <div className="bg-neutral-50 px-4 py-3 text-xs font-black uppercase tracking-wider text-neutral-500 sm:px-8">
                  {group.title}
                </div>

                {group.metrics.map((metric) => (
                  <ComparisonRow
                    key={metric.label}
                    metric={metric}
                  />
                ))}
              </div>
            ))}
          </div>

          <div className="grid gap-4 border-t border-neutral-100 bg-neutral-50 p-6 sm:grid-cols-2">
            <Link
              href={`/players/${firstSummary.player_id}`}
              className="rounded-lg border border-neutral-300 bg-white px-5 py-3 text-center font-black text-neutral-700 transition hover:border-red-300 hover:text-red-700"
            >
              View {firstSummary.display_name}
            </Link>

            <Link
              href={`/players/${secondSummary.player_id}`}
              className="rounded-lg border border-neutral-300 bg-white px-5 py-3 text-center font-black text-neutral-700 transition hover:border-red-300 hover:text-red-700"
            >
              View {secondSummary.display_name}
            </Link>
          </div>
        </div>
      )}
    </section>
  );
}

function PlayerSelector({
  title,
  selectedPlayer,
  disabled,
  onSelect,
  onClear,
}: {
  title: string;
  selectedPlayer: Player | null;
  disabled: boolean;
  onSelect: (player: Player) => void;
  onClear: () => void;
}) {
  return (
    <div className="surface p-5">
      <p className="mb-5 text-xs font-black uppercase tracking-wider text-red-700">
        {title}
      </p>

      <PlayerAutocomplete
        label="Player name"
        placeholder="Start typing a player name..."
        selectedPlayer={selectedPlayer}
        onSelect={onSelect}
        onClear={onClear}
        disabled={disabled}
      />
    </div>
  );
}

function ComparisonPlayerHeader({
  player,
  summary,
  align,
}: {
  player: Player | null;
  summary: SeasonSummary;
  align: "left" | "right";
}) {
  return (
    <div
      className={[
        "flex items-center gap-3",
        align === "right"
          ? "flex-row-reverse text-right"
          : "",
      ].join(" ")}
    >
      <PlayerAvatar
        name={summary.display_name}
        headshot={player?.headshot ?? null}
        size="md"
      />

      <div className="min-w-0">
        <h3 className="truncate text-lg font-black">
          {summary.display_name}
        </h3>

        <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-neutral-300">
          <span>{summary.position ?? "Unknown"}</span>
          <span>/</span>
          <TeamBadge team={summary.latest_team} />
          <ByeWeekBadge
            byeWeek={summary.bye_week}
          />
        </div>
      </div>
    </div>
  );
}

function ComparisonRow({
  metric,
}: {
  metric: ComparisonMetric;
}) {
  const firstWins = metric.lowerIsBetter
    ? metric.firstValue < metric.secondValue
    : metric.firstValue > metric.secondValue;

  const secondWins = metric.lowerIsBetter
    ? metric.secondValue < metric.firstValue
    : metric.secondValue > metric.firstValue;

  const tied = metric.firstValue === metric.secondValue;

  function formatValue(value: number) {
    if (metric.format === "decimal") {
      return value.toFixed(1);
    }

    return value.toLocaleString();
  }

  return (
    <div className="grid grid-cols-[1fr_auto_1fr] items-center border-b border-neutral-100 px-4 py-4 sm:px-8">
      <p
        className={[
          "rounded-lg px-3 py-2 text-left text-lg font-black",
          firstWins
            ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
            : "text-neutral-700",
        ].join(" ")}
      >
        {formatValue(metric.firstValue)}
      </p>

      <p className="px-4 text-center text-xs font-black uppercase tracking-wider text-neutral-500">
        {metric.label}
        {tied ? " / Tie" : ""}
      </p>

      <p
        className={[
          "rounded-lg px-3 py-2 text-right text-lg font-black",
          secondWins
            ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
            : "text-neutral-700",
        ].join(" ")}
      >
        {formatValue(metric.secondValue)}
      </p>
    </div>
  );
}
