"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, LoaderCircle } from "lucide-react";
import { AIAnalysisCard } from "@/components/ai-analysis-card";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import PlayerAvatar from "@/components/player-avatar";
import { PlayerInjuryStatus } from "@/components/player-injury";
import {
  EmptyState,
  ErrorState,
  FieldCard,
  StatCard,
  StatusBadge,
} from "@/components/platform-ui";
import { TeamBadge, TeamIdentity } from "@/components/team-identity";
import {
  getAIAdvisorStatus,
  getPlayerContext,
  requestPlayerAIAnalysis,
} from "@/lib/ai-advisor-api";
import { formatAvailability } from "@/lib/format";
import type { AIAdvisorResponse } from "@/types/ai-advisor";
import type {
  Player,
  PlayerWeeklyStatsResponse,
  WeeklyStat,
} from "@/types/api";
import type { PlayerContextResponse } from "@/types/context-engine";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;

export default function PlayerProfilePage() {
  const params = useParams<{ gsis_id: string }>();
  const gsisId = params.gsis_id;

  const [player, setPlayer] = useState<Player | null>(null);
  const [weeklyStats, setWeeklyStats] = useState<WeeklyStat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [aiAnalysis, setAiAnalysis] =
    useState<AIAdvisorResponse | null>(null);
  const [playerContext, setPlayerContext] =
    useState<PlayerContextResponse | null>(null);
  const [isAiLoading, setIsAiLoading] =
    useState(false);
  const [aiMessage, setAiMessage] = useState("");
  const isTeamDefenseProfile =
    gsisId.toUpperCase().startsWith(
      "TEAM-DEF-",
    );
  const isKickerProfile =
    (player?.position ?? "").toUpperCase() === "K";

  useEffect(() => {
    async function loadPlayerProfile() {
      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        setIsLoading(false);
        return;
      }

      setIsLoading(true);
      setError("");

      try {
        const encodedPlayerId = encodeURIComponent(gsisId);

        const [playerResponse, weeklyStatsResponse] = await Promise.all([
          fetch(`${API_BASE_URL}/players/${encodedPlayerId}`),
          fetch(
            `${API_BASE_URL}/players/${encodedPlayerId}/weekly-stats?season=${ACTIVE_SEASON}`,
          ),
        ]);

        if (playerResponse.status === 404) {
          setError("Player not found.");
          return;
        }

        if (!playerResponse.ok) {
          throw new Error(
            `Player request failed with status ${playerResponse.status}.`,
          );
        }

        if (!weeklyStatsResponse.ok) {
          throw new Error(
            `Weekly statistics request failed with status ${weeklyStatsResponse.status}.`,
          );
        }

        const playerData: Player = await playerResponse.json();

        const weeklyStatsData: PlayerWeeklyStatsResponse =
          await weeklyStatsResponse.json();

        setPlayer(playerData);
        setWeeklyStats(weeklyStatsData.records);
      } catch (requestError) {
        console.error(requestError);
        setError(
          "The player profile could not be loaded. Make sure FastAPI is running.",
        );
      } finally {
        setIsLoading(false);
      }
    }

    if (gsisId) {
      loadPlayerProfile();
    }
  }, [gsisId]);

  const regularSeasonStats = useMemo(
    () =>
      weeklyStats
        .filter((record) => record.season_type === "REG")
        .sort((firstRecord, secondRecord) => firstRecord.week - secondRecord.week),
    [weeklyStats],
  );

  const contextWeek = useMemo(() => {
    const latestWeek = Math.max(
      0,
      ...regularSeasonStats.map(
        (record) => record.week,
      ),
    );

    return latestWeek > 0 ? latestWeek : 1;
  }, [regularSeasonStats]);

  useEffect(() => {
    if (!player || isTeamDefenseProfile) {
      return;
    }

    const controller = new AbortController();
    const activePlayer = player;

    async function loadPlayerAI() {
      setAiAnalysis(null);
      setPlayerContext(null);
      setIsAiLoading(true);
      setAiMessage("");

      try {
        const status = await getAIAdvisorStatus(
          controller.signal,
        );

        if (status.status === "unavailable") {
          setAiAnalysis(null);
          setAiMessage(
            "AI context unavailable. Player profile remains available.",
          );
          const context = await getPlayerContext(
            activePlayer.gsis_id,
            ACTIVE_SEASON,
            contextWeek,
            "ppr",
            controller.signal,
          );
          setPlayerContext(context);
          return;
        }

        const [contextResult, aiResult] =
          await Promise.allSettled([
            getPlayerContext(
              activePlayer.gsis_id,
              ACTIVE_SEASON,
              contextWeek,
              "ppr",
              controller.signal,
            ),
            requestPlayerAIAnalysis(
              {
                player_id: activePlayer.gsis_id,
                season: ACTIVE_SEASON,
                week: contextWeek,
                scoring_format: "ppr",
              },
              controller.signal,
            ),
          ]);

        if (contextResult.status === "fulfilled") {
          setPlayerContext(contextResult.value);
        }

        if (aiResult.status === "fulfilled") {
          setAiAnalysis(aiResult.value);
          setAiMessage("");
        } else {
          setAiAnalysis(null);
          setAiMessage(
            "AI context unavailable. Player profile remains available.",
          );
        }
      } catch (requestError) {
        if (
          requestError instanceof DOMException &&
          requestError.name === "AbortError"
        ) {
          return;
        }

        console.error(requestError);
        setAiAnalysis(null);
        setAiMessage(
          "AI context unavailable. Player profile remains available.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setIsAiLoading(false);
        }
      }
    }

    void loadPlayerAI();

    return () => {
      controller.abort();
    };
  }, [player, contextWeek, isTeamDefenseProfile]);

  const seasonSummary = useMemo(() => {
    const gamesPlayed = regularSeasonStats.length;

    const totalFantasyPointsPpr = regularSeasonStats.reduce(
      (total, record) => total + (record.fantasy_points_ppr ?? 0),
      0,
    );

    const passingYards = regularSeasonStats.reduce(
      (total, record) => total + (record.passing_yards ?? 0),
      0,
    );

    const passingTouchdowns = regularSeasonStats.reduce(
      (total, record) => total + (record.passing_tds ?? 0),
      0,
    );

    const passingInterceptions = regularSeasonStats.reduce(
      (total, record) => total + (record.passing_interceptions ?? 0),
      0,
    );

    const rushingYards = regularSeasonStats.reduce(
      (total, record) => total + (record.rushing_yards ?? 0),
      0,
    );

    const rushingTouchdowns = regularSeasonStats.reduce(
      (total, record) => total + (record.rushing_tds ?? 0),
      0,
    );

    const receptions = regularSeasonStats.reduce(
      (total, record) => total + (record.receptions ?? 0),
      0,
    );

    const receivingYards = regularSeasonStats.reduce(
      (total, record) => total + (record.receiving_yards ?? 0),
      0,
    );

    const receivingTouchdowns = regularSeasonStats.reduce(
      (total, record) => total + (record.receiving_tds ?? 0),
      0,
    );

    const fieldGoalsMade = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_fg_made ?? 0),
      0,
    );

    const fieldGoalAttempts = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_fg_attempts ?? 0),
      0,
    );

    const fieldGoalsMissed = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_fg_missed ?? 0),
      0,
    );

    const fieldGoals40Plus = regularSeasonStats.reduce(
      (total, record) =>
        total +
        (record.kicking_fg_made_40_49 ?? 0) +
        (record.kicking_fg_made_50_59 ?? 0) +
        (record.kicking_fg_made_60_plus ?? 0),
      0,
    );

    const fieldGoals50Plus = regularSeasonStats.reduce(
      (total, record) =>
        total +
        (record.kicking_fg_made_50_59 ?? 0) +
        (record.kicking_fg_made_60_plus ?? 0),
      0,
    );

    const extraPointsMade = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_xp_made ?? 0),
      0,
    );

    const extraPointAttempts = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_xp_attempts ?? 0),
      0,
    );

    const extraPointsMissed = regularSeasonStats.reduce(
      (total, record) => total + (record.kicking_xp_missed ?? 0),
      0,
    );

    const fantasyPointsPerGame =
      gamesPlayed > 0 ? totalFantasyPointsPpr / gamesPlayed : 0;
    const fieldGoalPercentage =
      fieldGoalAttempts > 0
        ? (fieldGoalsMade / fieldGoalAttempts) * 100
        : 0;
    const extraPointPercentage =
      extraPointAttempts > 0
        ? (extraPointsMade / extraPointAttempts) * 100
        : 0;

    return {
      gamesPlayed,
      totalFantasyPointsPpr,
      fantasyPointsPerGame,
      passingYards,
      passingTouchdowns,
      passingInterceptions,
      rushingYards,
      rushingTouchdowns,
      receptions,
      receivingYards,
      receivingTouchdowns,
      fieldGoalsMade,
      fieldGoalAttempts,
      fieldGoalsMissed,
      fieldGoalPercentage,
      fieldGoals40Plus,
      fieldGoals50Plus,
      extraPointsMade,
      extraPointAttempts,
      extraPointsMissed,
      extraPointPercentage,
    };
  }, [regularSeasonStats]);

  if (isLoading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="flex items-center gap-3 text-neutral-600">
          <LoaderCircle className="animate-spin" size={24} />
          Loading{" "}
          {isTeamDefenseProfile
            ? "team defense"
            : "player"}{" "}
          profile...
        </div>
      </div>
    );
  }

  if (error || !player) {
    return (
      <section className="mx-auto max-w-5xl">
        <Link
          href="/players"
          className="inline-flex items-center gap-2 text-sm font-black uppercase text-red-700"
        >
          <ArrowLeft size={18} />
          Back to player search
        </Link>

        <div className="mt-4">
          <ErrorState
            message={
              error ||
              (isTeamDefenseProfile
                ? "Team defense not found."
                : "Player not found.")
            }
          />
        </div>
      </section>
    );
  }

  return (
    <section className="mx-auto max-w-5xl">
      <Link
        href="/players"
        className="inline-flex items-center gap-2 text-sm font-black uppercase text-red-700 hover:text-red-800"
      >
        <ArrowLeft size={18} />
        Back to player search
      </Link>

      <div className="surface mt-4 overflow-hidden">
        <div className="border-b border-neutral-800 bg-neutral-900 px-5 py-7 text-white sm:px-8">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
            <PlayerAvatar
              name={player.display_name}
              headshot={player.headshot}
              size="lg"
            />

            <div>
              <TeamBadge team={player.latest_team} showName />

              <h1 className="mt-2 text-4xl font-black tracking-tight text-white">
                {player.display_name}
              </h1>

              <div className="mt-3 flex flex-wrap items-center gap-2 text-base font-semibold text-neutral-200">
                <span>{player.position ?? "Unknown position"}</span>
                {player.jersey_number !== null &&
                  !isTeamDefenseProfile && (
                  <span>/ #{player.jersey_number}</span>
                )}
                <ByeWeekBadge
                  byeWeek={player.bye_week}
                />
                {player.status && (
                  <StatusBadge tone="light">{player.status}</StatusBadge>
                )}
              </div>
            </div>
          </div>
        </div>

        {!isTeamDefenseProfile && (
          <section className="border-b border-neutral-200 p-5 lg:p-6">
            <h2 className="mb-3 text-lg font-black text-neutral-950">Current Injury &amp; Availability</h2>
            <PlayerInjuryStatus injury={player.injury} detailed />
          </section>
        )}

        <div className="border-b border-neutral-100 p-5 lg:p-6">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              {ACTIVE_SEASON} regular season
            </p>

            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              {isTeamDefenseProfile
                ? "Defensive Matchup Summary"
                : "Fantasy Summary"}
            </h2>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {isKickerProfile ? (
              <>
                <StatCard
                  label="PPR Fantasy Points"
                  value={seasonSummary.totalFantasyPointsPpr.toFixed(1)}
                />
                <StatCard
                  label="Fantasy Points/Game"
                  value={seasonSummary.fantasyPointsPerGame.toFixed(1)}
                />
                <StatCard
                  label="Games Played"
                  value={seasonSummary.gamesPlayed.toString()}
                />
                <StatCard
                  label="Field Goals"
                  value={`${seasonSummary.fieldGoalsMade}/${seasonSummary.fieldGoalAttempts}`}
                />
                <StatCard
                  label="Field Goal %"
                  value={`${seasonSummary.fieldGoalPercentage.toFixed(1)}%`}
                />
                <StatCard
                  label="Missed Field Goals"
                  value={seasonSummary.fieldGoalsMissed.toString()}
                />
                <StatCard
                  label="40+ Yard Makes"
                  value={seasonSummary.fieldGoals40Plus.toString()}
                />
                <StatCard
                  label="50+ Yard Makes"
                  value={seasonSummary.fieldGoals50Plus.toString()}
                />
                <StatCard
                  label="Extra Points"
                  value={`${seasonSummary.extraPointsMade}/${seasonSummary.extraPointAttempts}`}
                />
                <StatCard
                  label="Extra Point %"
                  value={`${seasonSummary.extraPointPercentage.toFixed(1)}%`}
                />
                <StatCard
                  label="Missed Extra Points"
                  value={seasonSummary.extraPointsMissed.toString()}
                />
              </>
            ) : (
              <>
                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Opponent PPR Points"
                      : "PPR Fantasy Points"
                  }
                  value={seasonSummary.totalFantasyPointsPpr.toFixed(1)}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Opponent PPR/Game"
                      : "Fantasy Points/Game"
                  }
                  value={seasonSummary.fantasyPointsPerGame.toFixed(1)}
                />

                <StatCard
                  label="Games Played"
                  value={seasonSummary.gamesPlayed.toString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Pass Yards Allowed"
                      : "Passing Yards"
                  }
                  value={seasonSummary.passingYards.toLocaleString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Pass TDs Allowed"
                      : "Passing TDs"
                  }
                  value={seasonSummary.passingTouchdowns.toString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "INTs Thrown Against"
                      : "Interceptions"
                  }
                  value={seasonSummary.passingInterceptions.toString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Rush Yards Allowed"
                      : "Rushing Yards"
                  }
                  value={seasonSummary.rushingYards.toLocaleString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Rush TDs Allowed"
                      : "Rushing TDs"
                  }
                  value={seasonSummary.rushingTouchdowns.toString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Receptions Allowed"
                      : "Receptions"
                  }
                  value={seasonSummary.receptions.toString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Receiving Yards Allowed"
                      : "Receiving Yards"
                  }
                  value={seasonSummary.receivingYards.toLocaleString()}
                />

                <StatCard
                  label={
                    isTeamDefenseProfile
                      ? "Receiving TDs Allowed"
                      : "Receiving TDs"
                  }
                  value={seasonSummary.receivingTouchdowns.toString()}
                />
              </>
            )}
          </div>
          {isTeamDefenseProfile && (
            <p className="mt-4 text-sm font-semibold leading-6 text-neutral-500">
              Defensive stats are calculated from opponent offensive
              production recorded against this team. Dedicated DST scoring
              categories such as sacks, defensive touchdowns, and points
              allowed are not yet available in the weekly fantasy table.
            </p>
          )}
        </div>

        <div className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-4 lg:p-6">
          <ProfileField
            label="Position"
            value={player.position ?? "Unavailable"}
          />

          <ProfileField
            label="Team"
            value={formatAvailability(player.latest_team)}
          />

          <ProfileField
            label="Bye week"
            value={
              player.bye_week
                ? `Week ${player.bye_week}`
                : "Unavailable"
            }
          />

          <ProfileField
            label="College"
            value={
              isTeamDefenseProfile
                ? "Team defense"
                : (player.college_name ?? "Unavailable")
            }
          />

          <ProfileField
            label="Experience"
            value={
              player.years_of_experience !== null &&
              player.years_of_experience !== undefined
                ? `${player.years_of_experience} years`
                : "Unavailable"
            }
          />

          <ProfileField
            label="Height"
            value={player.height ?? "Unavailable"}
          />

          <ProfileField
            label="Weight"
            value={
              player.weight !== null &&
              player.weight !== undefined
                ? `${player.weight} lb`
                : "Unavailable"
            }
          />

          <ProfileField
            label="Rookie season"
            value={player.rookie_season?.toString() ?? "Unavailable"}
          />

          <ProfileField label="GSIS ID" value={player.gsis_id} />
        </div>

        <div className="border-t border-neutral-100 px-5 py-5 lg:px-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <TeamIdentity
              team={player.latest_team}
              label="Current Team"
            />

            {!isTeamDefenseProfile && (
              <Link
                href={`/compare`}
                className="inline-flex items-center justify-center rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:border-red-300 hover:text-red-700"
              >
                Open Player Comparison
              </Link>
            )}
          </div>
        </div>

        {!isTeamDefenseProfile && (
          <div className="border-t border-neutral-100 p-5 lg:p-6">
          <h2 className="text-xl font-black text-neutral-950">
            Draft Information
          </h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <ProfileField
              label="Draft year"
              value={player.draft_year?.toString() ?? "Undrafted"}
            />

            <ProfileField
              label="Draft team"
              value={player.draft_team ?? "Unavailable"}
            />

            <ProfileField
              label="Draft round"
              value={player.draft_round?.toString() ?? "Unavailable"}
            />

            <ProfileField
              label="Draft pick"
              value={player.draft_pick?.toString() ?? "Unavailable"}
            />
          </div>
        </div>
        )}

        {!isTeamDefenseProfile && (
          <div className="border-t border-neutral-100 p-5 lg:p-6">
            <div className="grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
              <AIAnalysisCard
                title="Fantasy IQ AI Take"
                analysis={aiAnalysis}
                isLoading={isAiLoading}
                unavailableMessage={
                  aiMessage ||
                  "AI context unavailable. Player profile remains available."
                }
                context={playerContext}
              />
              <PlayerContextPanel
                context={playerContext}
                isLoading={isAiLoading}
                position={player.position}
              />
            </div>
          </div>
        )}

        <div className="border-t border-neutral-100 p-5 lg:p-6">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              {ACTIVE_SEASON} season
            </p>

            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              {isTeamDefenseProfile
                ? "Weekly Defensive Game Log"
                : "Weekly Game Log"}
            </h2>
          </div>

          {regularSeasonStats.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                message={
                  isTeamDefenseProfile
                    ? "No weekly defensive matchup statistics are available for this team."
                    : "No weekly statistics are available for this player."
                }
              />
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-lg border border-neutral-200">
              {isKickerProfile ? (
                <KickerGameLog records={regularSeasonStats} />
              ) : (
                <StandardGameLog
                  records={regularSeasonStats}
                  isTeamDefenseProfile={isTeamDefenseProfile}
                />
              )}
            </div>
          )}
        </div>

      </div>
    </section>
  );
}

function KickerGameLog({
  records,
}: {
  records: WeeklyStat[];
}) {
  return (
    <table className="w-full min-w-[900px] border-collapse text-left">
      <thead>
        <tr className="bg-neutral-900 text-xs font-black uppercase tracking-wider text-white">
          <th className="px-4 py-3">Week</th>
          <th className="px-4 py-3">Matchup</th>
          <th className="px-4 py-3">FG</th>
          <th className="px-4 py-3">FG Miss</th>
          <th className="px-4 py-3">0-19</th>
          <th className="px-4 py-3">20-29</th>
          <th className="px-4 py-3">30-39</th>
          <th className="px-4 py-3">40-49</th>
          <th className="px-4 py-3">50-59</th>
          <th className="px-4 py-3">60+</th>
          <th className="px-4 py-3">XP</th>
          <th className="px-4 py-3">XP Miss</th>
          <th className="px-4 py-3">PPR Points</th>
        </tr>
      </thead>

      <tbody>
        {records.map((record) => (
          <tr
            key={record.weekly_stat_id}
            className="border-b border-neutral-100 text-sm font-semibold text-neutral-800 hover:bg-neutral-50"
          >
            <td className="px-4 py-4 font-black">{record.week}</td>
            <td className="px-4 py-4">
              {record.team ?? "-"} vs. {record.opponent_team ?? "-"}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made ?? 0}/
              {record.kicking_fg_attempts ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_missed ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_0_19 ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_20_29 ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_30_39 ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_40_49 ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_50_59 ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_fg_made_60_plus ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_xp_made ?? 0}/
              {record.kicking_xp_attempts ?? 0}
            </td>
            <td className="px-4 py-4">
              {record.kicking_xp_missed ?? 0}
            </td>
            <td className="px-4 py-4 font-black text-red-700">
              {(record.fantasy_points_ppr ?? 0).toFixed(1)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PlayerContextPanel({
  context,
  isLoading,
  position,
}: {
  context: PlayerContextResponse | null;
  isLoading: boolean;
  position: string | null;
}) {
  if (isLoading && !context) {
    return (
      <section className="surface p-5">
        <h2 className="text-lg font-black text-neutral-950">
          Matchup Context
        </h2>
        <div className="mt-4 space-y-3">
          <div className="h-4 w-3/4 animate-pulse rounded bg-neutral-200" />
          <div className="h-4 w-full animate-pulse rounded bg-neutral-200" />
          <div className="h-4 w-2/3 animate-pulse rounded bg-neutral-200" />
        </div>
      </section>
    );
  }

  if (!context) {
    return (
      <section className="surface p-5">
        <h2 className="text-lg font-black text-neutral-950">
          Matchup Context
        </h2>
        <p className="mt-3 text-sm font-semibold leading-6 text-neutral-500">
          Context Engine data is unavailable for this player and week.
        </p>
      </section>
    );
  }

  const usageMetrics =
    buildUsageMetrics(context, position);

  return (
    <section className="surface p-5">
      <h2 className="text-lg font-black text-neutral-950">
        Matchup Context
      </h2>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <ContextStat
          label="Opponent"
          value={
            context.game.is_bye_week
              ? `Bye Week ${context.week}`
              : context.game.opponent ?? "Unavailable"
          }
        />
        <ContextStat
          label="Home/Away"
          value={formatHomeAway(
            context.game.home_away,
          )}
        />
        <ContextStat
          label="Matchup"
          value={formatContextLabel(
            context.defensive_matchup
              .matchup_rating,
          )}
        />
        <ContextStat
          label="Recent PPG"
          value={formatNullableNumber(
            context.usage.recent_three_game_ppg,
          )}
        />
        <ContextStat
          label="Production Trend"
          value={formatTrend(
            context.usage.fantasy_trend,
          )}
        />
        <ContextStat
          label="Workload Trend"
          value={formatTrend(
            context.usage.workload_trend,
          )}
        />
      </div>

      {usageMetrics.length > 0 && (
        <div className="mt-4">
          <h3 className="text-xs font-black uppercase tracking-wide text-neutral-500">
            Usage Trend
          </h3>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {usageMetrics.map((metric) => (
              <ContextStat
                key={metric.label}
                label={metric.label}
                value={metric.value}
              />
            ))}
          </div>
        </div>
      )}

      <div className="mt-4">
        <h3 className="text-xs font-black uppercase tracking-wide text-neutral-500">
          Risk Factors
        </h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {buildRiskFactors(context).map(
            (risk) => (
              <span
                key={risk}
                className="rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-black uppercase tracking-wide text-amber-700"
              >
                {risk}
              </span>
            ),
          )}
        </div>
      </div>
    </section>
  );
}

function ContextStat({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-neutral-50 px-3 py-2">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>
      <p className="mt-1 font-black text-neutral-950">
        {value}
      </p>
    </div>
  );
}

function buildUsageMetrics(
  context: PlayerContextResponse,
  position: string | null,
) {
  const normalizedPosition =
    position?.toUpperCase() ?? "";
  const metrics: {
    label: string;
    value: string;
  }[] = [];

  if (normalizedPosition === "QB") {
    metrics.push({
      label: "Attempts/Game",
      value: formatNullableNumber(
        context.usage.attempts_per_game,
      ),
    });
    return metrics;
  }

  if (normalizedPosition === "RB") {
    metrics.push({
      label: "Carries/Game",
      value: formatNullableNumber(
        context.usage.carries_per_game,
      ),
    });
    metrics.push({
      label: "Targets/Game",
      value: formatNullableNumber(
        context.usage.targets_per_game,
      ),
    });
    return metrics;
  }

  if (
    normalizedPosition === "WR" ||
    normalizedPosition === "TE"
  ) {
    metrics.push({
      label: "Targets/Game",
      value: formatNullableNumber(
        context.usage.targets_per_game,
      ),
    });
    metrics.push({
      label: "Receptions/Game",
      value: formatNullableNumber(
        context.usage.receptions_per_game,
      ),
    });
  }

  return metrics;
}

function buildRiskFactors(
  context: PlayerContextResponse,
) {
  const risks: string[] = [];

  if (context.game.is_bye_week) {
    risks.push(`Bye Week ${context.week}`);
  }

  if (
    context.defensive_matchup
      .matchup_rating === "difficult" ||
    context.defensive_matchup
      .matchup_rating === "very_difficult"
  ) {
    risks.push(
      `${formatContextLabel(
        context.defensive_matchup
          .matchup_rating,
      )} Matchup`,
    );
  }

  if (
    context.usage.workload_trend === "down"
  ) {
    risks.push("Workload Trending Down");
  }

  if (
    context.weather.impact &&
    !["neutral", "indoor", "unknown"].includes(
      context.weather.impact,
    )
  ) {
    risks.push(
      formatContextLabel(
        context.weather.impact,
      ),
    );
  }

  return risks.length > 0
    ? risks
    : ["No major contextual risk flagged"];
}

function formatHomeAway(
  homeAway: PlayerContextResponse["game"]["home_away"],
) {
  if (homeAway === "home") {
    return "Home";
  }

  if (homeAway === "away") {
    return "Away";
  }

  return "Unknown";
}

function formatTrend(value: string) {
  if (value === "up") {
    return "Trending Up";
  }

  if (value === "down") {
    return "Trending Down";
  }

  if (value === "stable") {
    return "Stable";
  }

  return "Insufficient Data";
}

function formatNullableNumber(
  value: number | null,
) {
  return value === null
    ? "Unavailable"
    : value.toFixed(1);
}

function formatContextLabel(value: string) {
  return value
    .split("_")
    .filter(Boolean)
    .map(
      (word) =>
        `${word[0]?.toUpperCase() ?? ""}${word.slice(1)}`,
    )
    .join(" ");
}

function StandardGameLog({
  records,
  isTeamDefenseProfile,
}: {
  records: WeeklyStat[];
  isTeamDefenseProfile: boolean;
}) {
  return (
    <table className="w-full min-w-[900px] border-collapse text-left">
      <thead>
        <tr className="bg-neutral-900 text-xs font-black uppercase tracking-wider text-white">
          <th className="px-4 py-3">Week</th>
          <th className="px-4 py-3">Matchup</th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Pass Yds Allowed" : "Pass Yds"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Pass TD Allowed" : "Pass TD"}
          </th>
          <th className="px-4 py-3">INT</th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Rush Yds Allowed" : "Rush Yds"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Rush TD Allowed" : "Rush TD"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Rec Allowed" : "Receptions"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Rec Yds Allowed" : "Rec Yds"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Rec TD Allowed" : "Rec TD"}
          </th>
          <th className="px-4 py-3">
            {isTeamDefenseProfile ? "Opponent PPR" : "PPR Points"}
          </th>
        </tr>
      </thead>

      <tbody>
        {records.map((record) => (
          <tr
            key={record.weekly_stat_id}
            className="border-b border-neutral-100 text-sm font-semibold text-neutral-800 hover:bg-neutral-50"
          >
            <td className="px-4 py-4 font-black">{record.week}</td>
            <td className="px-4 py-4">
              {record.team ?? "-"} vs. {record.opponent_team ?? "-"}
            </td>
            <td className="px-4 py-4">{record.passing_yards ?? 0}</td>
            <td className="px-4 py-4">{record.passing_tds ?? 0}</td>
            <td className="px-4 py-4">
              {record.passing_interceptions ?? 0}
            </td>
            <td className="px-4 py-4">{record.rushing_yards ?? 0}</td>
            <td className="px-4 py-4">{record.rushing_tds ?? 0}</td>
            <td className="px-4 py-4">{record.receptions ?? 0}</td>
            <td className="px-4 py-4">{record.receiving_yards ?? 0}</td>
            <td className="px-4 py-4">{record.receiving_tds ?? 0}</td>
            <td className="px-4 py-4 font-black text-red-700">
              {(record.fantasy_points_ppr ?? 0).toFixed(1)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ProfileField({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return <FieldCard label={label} value={value} />;
}
