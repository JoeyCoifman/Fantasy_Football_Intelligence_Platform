"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, LoaderCircle } from "lucide-react";
import PlayerAvatar from "@/components/player-avatar";
import {
  EmptyState,
  ErrorState,
  FieldCard,
  StatCard,
  StatusBadge,
} from "@/components/platform-ui";
import { TeamBadge, TeamIdentity } from "@/components/team-identity";
import { formatAvailability } from "@/lib/format";
import type {
  Player,
  PlayerWeeklyStatsResponse,
  WeeklyStat,
} from "@/types/api";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;

export default function PlayerProfilePage() {
  const params = useParams<{ gsis_id: string }>();
  const gsisId = params.gsis_id;

  const [player, setPlayer] = useState<Player | null>(null);
  const [weeklyStats, setWeeklyStats] = useState<WeeklyStat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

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

    const fantasyPointsPerGame =
      gamesPlayed > 0 ? totalFantasyPointsPpr / gamesPlayed : 0;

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
    };
  }, [regularSeasonStats]);

  if (isLoading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="flex items-center gap-3 text-neutral-600">
          <LoaderCircle className="animate-spin" size={24} />
          Loading player profile...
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
          <ErrorState message={error || "Player not found."} />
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

      <div className="mt-4 overflow-hidden border border-neutral-300 bg-white shadow-sm">
        <div className="border-b-4 border-red-700 bg-neutral-950 px-5 py-7 text-white sm:px-8">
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
                {player.jersey_number !== null && (
                  <span>/ #{player.jersey_number}</span>
                )}
                {player.status && (
                  <StatusBadge tone="light">{player.status}</StatusBadge>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="border-b border-neutral-200 p-5 lg:p-6">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              {ACTIVE_SEASON} regular season
            </p>

            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              Fantasy Summary
            </h2>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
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
              label="Passing Yards"
              value={seasonSummary.passingYards.toLocaleString()}
            />

            <StatCard
              label="Passing TDs"
              value={seasonSummary.passingTouchdowns.toString()}
            />

            <StatCard
              label="Interceptions"
              value={seasonSummary.passingInterceptions.toString()}
            />

            <StatCard
              label="Rushing Yards"
              value={seasonSummary.rushingYards.toLocaleString()}
            />

            <StatCard
              label="Rushing TDs"
              value={seasonSummary.rushingTouchdowns.toString()}
            />

            <StatCard
              label="Receptions"
              value={seasonSummary.receptions.toString()}
            />

            <StatCard
              label="Receiving Yards"
              value={seasonSummary.receivingYards.toLocaleString()}
            />

            <StatCard
              label="Receiving TDs"
              value={seasonSummary.receivingTouchdowns.toString()}
            />
          </div>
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
            label="College"
            value={player.college_name ?? "Unavailable"}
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

        <div className="border-t border-neutral-200 px-5 py-5 lg:px-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <TeamIdentity
              team={player.latest_team}
              label="Current Team"
            />

            <Link
              href={`/compare`}
              className="inline-flex items-center justify-center border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:border-red-400 hover:text-red-700"
            >
              Open Player Comparison
            </Link>
          </div>
        </div>

        <div className="border-t border-neutral-200 p-5 lg:p-6">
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

        <div className="border-t border-neutral-200 p-5 lg:p-6">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              {ACTIVE_SEASON} season
            </p>

            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              Weekly Game Log
            </h2>
          </div>

          {regularSeasonStats.length === 0 ? (
            <div className="mt-4">
              <EmptyState message="No weekly statistics are available for this player." />
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto border border-neutral-200">
              <table className="w-full min-w-[900px] border-collapse text-left">
                <thead>
                  <tr className="bg-neutral-950 text-xs font-black uppercase tracking-wider text-white">
                    <th className="px-4 py-3">Week</th>
                    <th className="px-4 py-3">Matchup</th>
                    <th className="px-4 py-3">Pass Yds</th>
                    <th className="px-4 py-3">Pass TD</th>
                    <th className="px-4 py-3">INT</th>
                    <th className="px-4 py-3">Rush Yds</th>
                    <th className="px-4 py-3">Rush TD</th>
                    <th className="px-4 py-3">Receptions</th>
                    <th className="px-4 py-3">Rec Yds</th>
                    <th className="px-4 py-3">Rec TD</th>
                    <th className="px-4 py-3">PPR Points</th>
                  </tr>
                </thead>

                <tbody>
                  {regularSeasonStats.map((record) => (
                    <tr
                      key={record.weekly_stat_id}
                      className="border-b border-neutral-200 text-sm font-semibold text-neutral-800 hover:bg-neutral-100"
                    >
                      <td className="px-4 py-4 font-black">
                        {record.week}
                      </td>

                      <td className="px-4 py-4">
                        {record.team ?? "-"} vs. {record.opponent_team ?? "-"}
                      </td>

                      <td className="px-4 py-4">
                        {record.passing_yards ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.passing_tds ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.passing_interceptions ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.rushing_yards ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.rushing_tds ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.receptions ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.receiving_yards ?? 0}
                      </td>

                      <td className="px-4 py-4">
                        {record.receiving_tds ?? 0}
                      </td>

                      <td className="px-4 py-4 font-black text-red-700">
                        {(record.fantasy_points_ppr ?? 0).toFixed(1)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

      </div>
    </section>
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
