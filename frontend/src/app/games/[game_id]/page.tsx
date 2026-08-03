"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import type { ReactNode } from "react";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Clock3,
  Flame,
  LoaderCircle,
  MapPin,
  RefreshCw,
  Trophy,
} from "lucide-react";
import PlayerAvatar from "@/components/player-avatar";
import { TeamIdentity } from "@/components/team-identity";
import { getTeamDisplayName } from "@/lib/teams";
import { useAutoRefresh } from "@/hooks/use-auto-refresh";

type Game = {
  game_id: string;
  season: number;
  game_type: string;
  week: number;
  gameday: string;
  weekday: string;
  gametime: string | null;

  away_team: string;
  away_score: number | null;
  home_team: string;
  home_score: number | null;

  location: string | null;
  overtime: boolean;
  div_game: boolean;

  roof: string | null;
  surface: string | null;
  temp: number | null;
  wind: number | null;

  away_qb_id: string | null;
  home_qb_id: string | null;
  away_qb_name: string | null;
  home_qb_name: string | null;

  away_coach: string | null;
  home_coach: string | null;
  referee: string | null;

  stadium_id: string | null;
  stadium: string | null;
};

type Play = {
  play_record_id: number;
  game_id: string;
  play_id: number;
  season: number;
  week: number | null;

  quarter: number | null;
  game_clock: string | null;
  description: string | null;
  play_type: string | null;

  possession_team: string | null;
  defensive_team: string | null;

  down: number | null;
  yards_to_go: number | null;
  yardline_100: number | null;
  yards_gained: number | null;

  first_down: boolean;
  touchdown: boolean;

  passer_player_id: string | null;
  passer_player_name: string | null;
  receiver_player_id: string | null;
  receiver_player_name: string | null;
  rusher_player_id: string | null;
  rusher_player_name: string | null;
  touchdown_player_name: string | null;

  field_goal_result: string | null;
  extra_point_result: string | null;
  two_point_conversion_result: string | null;

  interception: boolean;
  interception_player_name: string | null;
  fumble_lost: boolean;
  sack: boolean;
  sack_player_name: string | null;

  penalty: boolean;
  penalty_team: string | null;
  penalty_player_name: string | null;
  penalty_yards: number | null;

  home_score: number | null;
  away_score: number | null;

  epa: number | null;
  wpa: number | null;

  drive_number: number | null;
  drive_result: string | null;
  drive_ended_with_score: boolean;
};

type GamePlaysResponse = {
  game_id: string;
  total_plays: number;
  plays: Play[];
};

type ScoringPlay = {
  play_id: number;
  quarter: number | null;
  game_clock: string | null;

  scoring_team: string | null;
  description: string | null;
  play_type: string | null;

  touchdown: boolean;
  touchdown_player_name: string | null;
  field_goal_result: string | null;
  extra_point_result: string | null;
  two_point_conversion_result: string | null;

  away_score: number | null;
  home_score: number | null;
};

type ScoringSummaryResponse = {
  game_id: string;
  total_scoring_plays: number;
  scoring_plays: ScoringPlay[];
};

type KeyPlay = {
  play_id: number;
  quarter: number | null;
  game_clock: string | null;

  possession_team: string | null;
  description: string | null;
  play_type: string | null;

  epa: number | null;
  wpa: number | null;

  touchdown: boolean;
  interception: boolean;
  fumble_lost: boolean;
  sack: boolean;

  away_score: number | null;
  home_score: number | null;
};

type KeyPlaysResponse = {
  game_id: string;
  total_key_plays: number;
  key_plays: KeyPlay[];
};

type GamePlayerLeader = {
  player_id: string;
  player_name: string;
  team: string | null;
  headshot: string | null;
  position: string | null;

  passing_attempts: number;
  passing_completions: number;
  passing_yards: number;
  passing_touchdowns: number;
  interceptions: number;

  carries: number;
  rushing_yards: number;
  rushing_touchdowns: number;

  targets: number;
  receptions: number;
  receiving_yards: number;
  receiving_touchdowns: number;

  fantasy_points_ppr: number;
};

type GameLeadersResponse = {
  game_id: string;
  passing_leaders: GamePlayerLeader[];
  rushing_leaders: GamePlayerLeader[];
  receiving_leaders: GamePlayerLeader[];
  fantasy_leaders: GamePlayerLeader[];
};

type PlayFilter =
  | "all"
  | "scoring"
  | "turnovers"
  | "passing"
  | "rushing"
  | "penalties"
  | "sacks";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const GAME_REFRESH_INTERVAL_MS = 30_000;

const PLAY_FILTERS: {
  value: PlayFilter;
  label: string;
}[] = [
  { value: "all", label: "All Plays" },
  { value: "scoring", label: "Scoring" },
  { value: "turnovers", label: "Turnovers" },
  { value: "passing", label: "Passing" },
  { value: "rushing", label: "Rushing" },
  { value: "penalties", label: "Penalties" },
  { value: "sacks", label: "Sacks" },
];

export default function GameDetailsPage() {
  const params = useParams<{ game_id: string }>();
  const gameId = params.game_id;

  const [game, setGame] = useState<Game | null>(null);
  const [plays, setPlays] = useState<Play[]>([]);
  const [scoringPlays, setScoringPlays] = useState<ScoringPlay[]>([]);
  const [keyPlays, setKeyPlays] = useState<KeyPlay[]>([]);
  const [gameLeaders, setGameLeaders] =
    useState<GameLeadersResponse | null>(null);

  const [selectedFilter, setSelectedFilter] =
    useState<PlayFilter>("all");

  const [expandedQuarters, setExpandedQuarters] = useState<
    Record<number, boolean>
  >({
    1: true,
    2: true,
    3: true,
    4: true,
    5: true,
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastRefreshedAt, setLastRefreshedAt] =
    useState<Date | null>(null);
  const [error, setError] = useState("");

  const loadGameDetails = useCallback(
    async (showLoading = true) => {
      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        setIsLoading(false);
        return;
      }

      if (!gameId) {
        return;
      }

      if (showLoading) {
        setIsLoading(true);
      } else {
        setIsRefreshing(true);
      }

      try {
        const encodedGameId = encodeURIComponent(gameId);

        const [
          gameResponse,
          playsResponse,
          scoringResponse,
          keyPlaysResponse,
          leadersResponse,
        ] = await Promise.all([
          fetch(`${API_BASE_URL}/games/${encodedGameId}`, {
            cache: "no-store",
          }),
          fetch(`${API_BASE_URL}/games/${encodedGameId}/plays`, {
            cache: "no-store",
          }),
          fetch(
            `${API_BASE_URL}/games/${encodedGameId}/scoring-summary`,
            {
              cache: "no-store",
            },
          ),
          fetch(
            `${API_BASE_URL}/games/${encodedGameId}/key-plays?limit=10`,
            {
              cache: "no-store",
            },
          ),
          fetch(`${API_BASE_URL}/games/${encodedGameId}/leaders`, {
            cache: "no-store",
          }),
        ]);

        if (gameResponse.status === 404) {
          setError("Game not found.");
          return;
        }

        if (!gameResponse.ok) {
          throw new Error(
            `Game request failed with status ${gameResponse.status}.`,
          );
        }

        if (!playsResponse.ok) {
          throw new Error(
            `Plays request failed with status ${playsResponse.status}.`,
          );
        }

        if (!scoringResponse.ok) {
          throw new Error(
            `Scoring request failed with status ${scoringResponse.status}.`,
          );
        }

        if (!keyPlaysResponse.ok) {
          throw new Error(
            `Key plays request failed with status ${keyPlaysResponse.status}.`,
          );
        }

        if (!leadersResponse.ok) {
          throw new Error(
            `Leaders request failed with status ${leadersResponse.status}.`,
          );
        }

        const [
          gameData,
          playsData,
          scoringData,
          keyPlaysData,
          leadersData,
        ]: [
          Game,
          GamePlaysResponse,
          ScoringSummaryResponse,
          KeyPlaysResponse,
          GameLeadersResponse,
        ] = await Promise.all([
          gameResponse.json(),
          playsResponse.json(),
          scoringResponse.json(),
          keyPlaysResponse.json(),
          leadersResponse.json(),
        ]);

        setGame(gameData);
        setPlays(playsData.plays);
        setScoringPlays(scoringData.scoring_plays);
        setKeyPlays(keyPlaysData.key_plays);
        setGameLeaders(leadersData);
        setLastRefreshedAt(new Date());
        setError("");
      } catch (requestError) {
        console.error(requestError);

        if (showLoading) {
          setError(
            "The game details could not be loaded. Make sure FastAPI is running and the game endpoints are available.",
          );
        }
      } finally {
        if (showLoading) {
          setIsLoading(false);
        } else {
          setIsRefreshing(false);
        }
      }
    },
    [gameId],
  );

  useEffect(() => {
    const initialLoadTimer = window.setTimeout(() => {
      void loadGameDetails(true);
    }, 0);

    return () => {
      window.clearTimeout(initialLoadTimer);
    };
  }, [loadGameDetails]);

  const shouldAutoRefresh =
    game === null ||
    !isGameCompleted(game) ||
    isGameToday(game);

  useAutoRefresh({
    enabled: Boolean(gameId) && shouldAutoRefresh,
    intervalMs: GAME_REFRESH_INTERVAL_MS,
    onRefresh: () => loadGameDetails(false),
    refreshWhenTabBecomesVisible: true,
  });

  const filteredPlays = useMemo(() => {
    return plays.filter((play) => {
      if (!play.description) {
        return false;
      }

      if (selectedFilter === "scoring") {
        return isScoringPlay(play);
      }

      if (selectedFilter === "turnovers") {
        return play.interception || play.fumble_lost;
      }

      if (selectedFilter === "passing") {
        return play.play_type === "pass";
      }

      if (selectedFilter === "rushing") {
        return play.play_type === "run";
      }

      if (selectedFilter === "penalties") {
        return play.penalty;
      }

      if (selectedFilter === "sacks") {
        return play.sack;
      }

      return !isAdministrativePlay(play);
    });
  }, [plays, selectedFilter]);

  const scoringPlaysByQuarter = useMemo(() => {
    return scoringPlays.reduce<Record<number, ScoringPlay[]>>(
      (groupedPlays, play) => {
        const quarter = play.quarter ?? 0;

        if (!groupedPlays[quarter]) {
          groupedPlays[quarter] = [];
        }

        groupedPlays[quarter].push(play);
        return groupedPlays;
      },
      {},
    );
  }, [scoringPlays]);

  const playsByQuarter = useMemo(() => {
    return filteredPlays.reduce<Record<number, Play[]>>(
      (groupedPlays, play) => {
        const quarter = play.quarter ?? 0;

        if (!groupedPlays[quarter]) {
          groupedPlays[quarter] = [];
        }

        groupedPlays[quarter].push(play);
        return groupedPlays;
      },
      {},
    );
  }, [filteredPlays]);

  const driveSummaries = useMemo(() => {
    const driveMap = new Map<number, Play[]>();

    for (const play of plays) {
      if (play.drive_number === null || !play.description) {
        continue;
      }

      const existingDrive = driveMap.get(play.drive_number) ?? [];
      existingDrive.push(play);
      driveMap.set(play.drive_number, existingDrive);
    }

    return Array.from(driveMap.entries()).map(
      ([driveNumber, drivePlays]) => {
        const validPlays = drivePlays.filter(
          (play) => !isAdministrativePlay(play),
        );

        const firstPlay = validPlays[0] ?? drivePlays[0];
        const lastPlay =
          validPlays[validPlays.length - 1] ??
          drivePlays[drivePlays.length - 1];

        const totalYards = validPlays.reduce(
          (total, play) => total + (play.yards_gained ?? 0),
          0,
        );

        return {
          driveNumber,
          team: firstPlay?.possession_team ?? "Unknown",
          quarter: firstPlay?.quarter ?? null,
          startingClock: firstPlay?.game_clock ?? null,
          playCount: validPlays.length,
          totalYards,
          result: lastPlay?.drive_result ?? "Drive Ended",
        };
      },
    );
  }, [plays]);

  function toggleQuarter(quarter: number) {
    setExpandedQuarters((currentState) => ({
      ...currentState,
      [quarter]: !currentState[quarter],
    }));
  }

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="flex items-center gap-3 font-semibold text-neutral-600">
          <LoaderCircle className="animate-spin" size={25} />
          Loading game details...
        </div>
      </div>
    );
  }

  if (error || !game) {
    return (
      <section className="mx-auto max-w-7xl">
        <Link
          href="/games"
          className="inline-flex items-center gap-2 font-black text-red-700"
        >
          <ArrowLeft size={18} />
          Back to Games
        </Link>

        <div className="mt-6 border border-red-200 bg-red-50 p-8 font-semibold text-red-700">
          {error || "Game not found."}
        </div>
      </section>
    );
  }

  const awayWon =
    game.away_score !== null &&
    game.home_score !== null &&
    game.away_score > game.home_score;

  const homeWon =
    game.away_score !== null &&
    game.home_score !== null &&
    game.home_score > game.away_score;

  return (
    <section className="mx-auto max-w-7xl">
      <Link
        href="/games"
        className="inline-flex items-center gap-2 font-black text-red-700 transition hover:text-red-800"
      >
        <ArrowLeft size={18} />
        Back to Games
      </Link>

      <header className="surface mt-5 overflow-hidden">
        <div className="border-b border-neutral-800 bg-neutral-900 px-6 py-5 text-white">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs font-black uppercase tracking-widest text-red-300">
                {formatGameType(game.game_type)} / Week {game.week}
              </p>

              <h1 className="mt-2 text-2xl font-black sm:text-3xl">
                {getTeamDisplayName(game.away_team)} at{" "}
                {getTeamDisplayName(game.home_team)}
              </h1>

              <p className="mt-2 text-sm font-semibold text-neutral-300">
                {game.weekday}, {formatGameDate(game.gameday)}
                {game.gametime
                  ? ` / ${formatGameTime(game.gametime)}`
                  : ""}
              </p>
            </div>

            <div
              className={[
                "rounded-full px-4 py-2 text-sm font-black uppercase tracking-wide",
                isGameCompleted(game)
                  ? "bg-white text-neutral-950"
                  : "bg-red-700 text-white",
              ].join(" ")}
            >
              {isGameCompleted(game)
                ? `Final${game.overtime ? " / OT" : ""}`
                : game.gametime
                  ? formatGameTime(game.gametime)
                  : "Time TBD"}
            </div>
          </div>
        </div>

        <div className="grid md:grid-cols-[1fr_auto_1fr] md:items-stretch">
          <TeamHeader
            team={game.away_team}
            quarterback={game.away_qb_name}
            coach={game.away_coach}
            score={game.away_score}
            winner={awayWon}
            alignment="left"
          />

          <div className="flex items-center justify-center border-y border-neutral-100 bg-neutral-50 px-6 py-4 font-black text-neutral-500 md:border-x md:border-y-0">
            VS
          </div>

          <TeamHeader
            team={game.home_team}
            quarterback={game.home_qb_name}
            coach={game.home_coach}
            score={game.home_score}
            winner={homeWon}
            alignment="right"
          />
        </div>

        <div className="grid border-t border-neutral-100 bg-neutral-50 sm:grid-cols-2 lg:grid-cols-4">
          <HeaderDetail
            icon={<MapPin size={17} />}
            label="Venue"
            value={game.stadium ?? "Unavailable"}
          />

          <HeaderDetail
            icon={<Trophy size={17} />}
            label="Matchup"
            value={
              game.div_game
                ? "Divisional Matchup"
                : "Non-Divisional Matchup"
            }
          />

          <HeaderDetail
            icon={<Clock3 size={17} />}
            label="Conditions"
            value={formatConditions(game)}
          />

          <HeaderDetail
            icon={<AlertTriangle size={17} />}
            label="Referee"
            value={game.referee ?? "Unavailable"}
          />
        </div>
      </header>

      {shouldAutoRefresh && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-blue-800">
          <div className="flex items-center gap-2">
            <RefreshCw
              size={16}
              className={isRefreshing ? "animate-spin" : ""}
            />

            <p className="text-sm font-bold">
              {isRefreshing
                ? "Refreshing game data..."
                : "This game refreshes automatically every 30 seconds."}
            </p>
          </div>

          {lastRefreshedAt && (
            <p className="text-xs font-semibold text-blue-700">
              Last checked {formatRefreshTime(lastRefreshedAt)}
            </p>
          )}
        </div>
      )}

      <GameRecap
        game={game}
        plays={plays}
        gameLeaders={gameLeaders}
      />

      <section className="surface mt-6 overflow-hidden">
        <SectionHeader
          eyebrow="Player Production"
          title="Game Leaders"
        />

        {!gameLeaders || !hasAnyGameLeaders(gameLeaders) ? (
          <EmptySection message="No game leaders are available for this game yet." />
        ) : (
          <div className="grid gap-px bg-neutral-200 lg:grid-cols-2 xl:grid-cols-4">
            <LeaderPanel
              title="Passing"
              leaders={gameLeaders.passing_leaders}
              icon={<BarChart3 size={17} />}
              getPrimaryStat={(player) =>
                `${formatWholeNumber(player.passing_yards)} YDS`
              }
              getSecondaryStat={(player) =>
                `${player.passing_completions}/${player.passing_attempts} CMP`
              }
              getDetailStat={(player) =>
                `${player.passing_touchdowns} TD / ${player.interceptions} INT`
              }
            />

            <LeaderPanel
              title="Rushing"
              leaders={gameLeaders.rushing_leaders}
              icon={<Flame size={17} />}
              getPrimaryStat={(player) =>
                `${formatWholeNumber(player.rushing_yards)} YDS`
              }
              getSecondaryStat={(player) =>
                `${player.carries} CAR`
              }
              getDetailStat={(player) =>
                `${player.rushing_touchdowns} TD`
              }
            />

            <LeaderPanel
              title="Receiving"
              leaders={gameLeaders.receiving_leaders}
              icon={<Trophy size={17} />}
              getPrimaryStat={(player) =>
                `${formatWholeNumber(player.receiving_yards)} YDS`
              }
              getSecondaryStat={(player) =>
                `${player.receptions}/${player.targets} REC`
              }
              getDetailStat={(player) =>
                `${player.receiving_touchdowns} TD`
              }
            />

            <LeaderPanel
              title="Fantasy"
              leaders={gameLeaders.fantasy_leaders}
              icon={<Trophy size={17} />}
              getPrimaryStat={(player) =>
                `${formatDecimal(player.fantasy_points_ppr)} PPR`
              }
              getSecondaryStat={(player) =>
                `${formatWholeNumber(
                  player.rushing_yards + player.receiving_yards,
                )} SCRIM`
              }
              getDetailStat={(player) =>
                `${player.receptions} REC / ${player.carries} CAR`
              }
            />
          </div>
        )}
      </section>

      <div className="mt-6 grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <section className="surface overflow-hidden">
          <SectionHeader
            eyebrow="Scoring Timeline"
            title="Scoring Summary"
          />

          {scoringPlays.length === 0 ? (
            <EmptySection message="No scoring plays were returned for this game." />
          ) : (
            <div className="divide-y divide-neutral-200">
              {Object.entries(scoringPlaysByQuarter)
                .sort(
                  ([firstQuarter], [secondQuarter]) =>
                    Number(firstQuarter) - Number(secondQuarter),
                )
                .map(([quarter, quarterScoringPlays]) => (
                  <div key={quarter}>
                    <div className="bg-neutral-50 px-5 py-3 text-xs font-black uppercase tracking-wider text-neutral-500">
                      {formatQuarter(Number(quarter))}
                    </div>

                    <div className="divide-y divide-neutral-100">
                      {quarterScoringPlays.map((play) => (
                        <ScoringPlayCard
                          key={play.play_id}
                          play={play}
                          awayTeam={game.away_team}
                          homeTeam={game.home_team}
                        />
                      ))}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </section>

        <section className="surface overflow-hidden">
          <SectionHeader
            eyebrow="Game Impact"
            title="Key Plays"
          />

          {keyPlays.length === 0 ? (
            <EmptySection message="No key plays were returned for this game." />
          ) : (
            <div className="divide-y divide-neutral-200">
              {keyPlays.map((play, index) => (
                <KeyPlayCard
                  key={play.play_id}
                  play={play}
                  rank={index + 1}
                />
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="surface mt-6 overflow-hidden">
        <SectionHeader
          eyebrow="Possession"
          title="Drive Summary"
        />

        {driveSummaries.length === 0 ? (
          <EmptySection message="No drive information is available." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[750px] text-left">
              <thead>
                <tr className="border-b border-neutral-100 bg-neutral-50 text-xs font-black uppercase tracking-wide text-neutral-500">
                  <th className="px-5 py-4">Drive</th>
                  <th className="px-5 py-4">Team</th>
                  <th className="px-5 py-4">Started</th>
                  <th className="px-5 py-4">Plays</th>
                  <th className="px-5 py-4">Net Yards</th>
                  <th className="px-5 py-4">Result</th>
                </tr>
              </thead>

              <tbody>
                {driveSummaries.map((drive) => (
                  <tr
                    key={drive.driveNumber}
                    className="border-b border-neutral-100 text-sm hover:bg-neutral-50"
                  >
                    <td className="px-5 py-4 font-black text-neutral-950">
                      {drive.driveNumber}
                    </td>

                    <td className="px-5 py-4">
                      <TeamBadge team={drive.team} />
                    </td>

                    <td className="px-5 py-4 font-semibold text-neutral-600">
                      {formatQuarter(drive.quarter)}
                      {drive.startingClock
                        ? ` / ${drive.startingClock}`
                        : ""}
                    </td>

                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {drive.playCount}
                    </td>

                    <td className="px-5 py-4 font-semibold text-neutral-700">
                      {formatSignedNumber(drive.totalYards)}
                    </td>

                    <td className="px-5 py-4">
                      <DriveResultBadge result={drive.result} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="surface mt-6 overflow-hidden">
        <div className="border-b border-neutral-100 px-5 py-5 sm:px-6">
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            Complete Game Log
          </p>

          <div className="mt-1 flex flex-wrap items-center justify-between gap-4">
            <h2 className="text-2xl font-black text-neutral-950">
              Play-by-Play
            </h2>

            <p className="text-sm font-semibold text-neutral-500">
              {filteredPlays.length} of {plays.length} plays
            </p>
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            {PLAY_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setSelectedFilter(filter.value)}
                className={[
                  "border px-4 py-2 text-xs font-black uppercase tracking-wide transition",
                  selectedFilter === filter.value
                    ? "border-red-700 bg-red-700 text-white"
                    : "border-neutral-300 bg-white text-neutral-700 hover:border-red-300 hover:text-red-700",
                ].join(" ")}
              >
                {filter.label}
              </button>
            ))}
          </div>
        </div>

        {Object.entries(playsByQuarter)
          .sort(
            ([firstQuarter], [secondQuarter]) =>
              Number(firstQuarter) - Number(secondQuarter),
          )
          .map(([quarterValue, quarterPlays]) => {
            const quarter = Number(quarterValue);
            const expanded = expandedQuarters[quarter] ?? true;

            return (
              <div
                key={quarter}
                className="border-b border-neutral-100 last:border-b-0"
              >
                <button
                  type="button"
                  onClick={() => toggleQuarter(quarter)}
                  className="flex w-full items-center justify-between bg-neutral-900 px-5 py-4 text-left text-white transition hover:bg-neutral-800"
                >
                  <div>
                    <p className="text-xs font-black uppercase tracking-wider text-red-300">
                      Game Period
                    </p>

                    <h3 className="mt-1 text-lg font-black">
                      {formatQuarter(quarter)}
                    </h3>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="text-sm font-semibold text-neutral-300">
                      {quarterPlays.length} plays
                    </span>

                    {expanded ? (
                      <ChevronUp size={20} />
                    ) : (
                      <ChevronDown size={20} />
                    )}
                  </div>
                </button>

                {expanded && (
                  <div className="divide-y divide-neutral-100">
                    {quarterPlays.map((play) => (
                      <PlayRow key={play.play_record_id} play={play} />
                    ))}
                  </div>
                )}
              </div>
            );
          })}

        {filteredPlays.length === 0 && (
          <EmptySection message="No plays matched this filter." />
        )}
      </section>
    </section>
  );
}

function LeaderPanel({
  title,
  leaders,
  icon,
  getPrimaryStat,
  getSecondaryStat,
  getDetailStat,
}: {
  title: string;
  leaders: GamePlayerLeader[];
  icon: ReactNode;
  getPrimaryStat: (player: GamePlayerLeader) => string;
  getSecondaryStat: (player: GamePlayerLeader) => string;
  getDetailStat: (player: GamePlayerLeader) => string;
}) {
  return (
    <div className="bg-white">
      <div className="flex items-center justify-between border-b border-neutral-100 px-5 py-4">
        <div className="flex items-center gap-2">
          <span className="text-red-700">{icon}</span>

          <h3 className="font-black text-neutral-950">
            {title}
          </h3>
        </div>

        <span className="text-xs font-black uppercase tracking-wide text-neutral-500">
          Top {Math.min(leaders.length, 5)}
        </span>
      </div>

      {leaders.length === 0 ? (
        <div className="px-5 py-6 text-sm font-semibold text-neutral-500">
          No leaders.
        </div>
      ) : (
        <div className="divide-y divide-neutral-100">
          {leaders.slice(0, 5).map((player, index) => (
            <PlayerLeaderRow
              key={`${title}-${player.player_id}`}
              player={player}
              rank={index + 1}
              primaryStat={getPrimaryStat(player)}
              secondaryStat={getSecondaryStat(player)}
              detailStat={getDetailStat(player)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function GameRecap({
  game,
  plays,
  gameLeaders,
}: {
  game: Game;
  plays: Play[];
  gameLeaders: GameLeadersResponse | null;
}) {
  const gameCompleted =
    game.away_score !== null && game.home_score !== null;
  const winner =
    gameCompleted &&
    game.away_score !== null &&
    game.home_score !== null &&
    game.away_score !== game.home_score
      ? game.away_score > game.home_score
        ? game.away_team
        : game.home_team
      : null;
  const topPasser = gameLeaders?.passing_leaders[0] ?? null;
  const topRusher = gameLeaders?.rushing_leaders[0] ?? null;
  const topReceiver = gameLeaders?.receiving_leaders[0] ?? null;
  const topFantasy = gameLeaders?.fantasy_leaders[0] ?? null;
  const turnovers = plays.filter(
    (play) => play.interception || play.fumble_lost,
  ).length;

  return (
    <section className="surface mt-6 overflow-hidden">
      <SectionHeader
        eyebrow="Game Recap"
        title={gameCompleted ? "Final Snapshot" : "Pregame Snapshot"}
      />

      <div className="grid gap-4 p-5 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded-lg bg-neutral-900 p-5 text-white">
          <p className="text-xs font-black uppercase tracking-wider text-red-300">
            Summary
          </p>

          <p className="mt-3 text-lg font-semibold leading-7">
            {gameCompleted && winner ? (
              <>
                <strong>{winner}</strong> defeated{" "}
                {winner === game.away_team ? game.home_team : game.away_team}{" "}
                {game.away_score}-{game.home_score}.
              </>
            ) : gameCompleted ? (
              <>
                {game.away_team} and {game.home_team} finished tied{" "}
                {game.away_score}-{game.home_score}.
              </>
            ) : (
              <>
                {game.away_team} visits {game.home_team} at{" "}
                {game.stadium ?? "a venue to be announced"}.
              </>
            )}{" "}
            {turnovers > 0
              ? `The game log includes ${turnovers} turnover${
                  turnovers === 1 ? "" : "s"
                }.`
              : "No turnovers are listed in the available play data."}
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <RecapLeader
            label="Leading Passer"
            leader={topPasser}
            value={
              topPasser
                ? `${formatWholeNumber(topPasser.passing_yards)} pass yds`
                : "Unavailable"
            }
          />

          <RecapLeader
            label="Leading Rusher"
            leader={topRusher}
            value={
              topRusher
                ? `${formatWholeNumber(topRusher.rushing_yards)} rush yds`
                : "Unavailable"
            }
          />

          <RecapLeader
            label="Leading Receiver"
            leader={topReceiver}
            value={
              topReceiver
                ? `${formatWholeNumber(topReceiver.receiving_yards)} rec yds`
                : "Unavailable"
            }
          />

          <RecapLeader
            label="Top Fantasy"
            leader={topFantasy}
            value={
              topFantasy
                ? `${formatDecimal(topFantasy.fantasy_points_ppr)} PPR`
                : "Unavailable"
            }
          />
        </div>
      </div>
    </section>
  );
}

function RecapLeader({
  label,
  leader,
  value,
}: {
  label: string;
  leader: GamePlayerLeader | null;
  value: string;
}) {
  return (
    <div className="flex items-center gap-3 rounded-lg border border-neutral-200 bg-neutral-50 p-4">
      <PlayerAvatar
        name={leader?.player_name ?? label}
        headshot={leader?.headshot ?? null}
        size="sm"
      />

      <div className="min-w-0">
        <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
          {label}
        </p>

        <p className="mt-1 truncate font-black text-neutral-950">
          {leader?.player_name ?? "Unavailable"}
        </p>

        <p className="mt-1 text-sm font-semibold text-red-700">
          {value}
        </p>
      </div>
    </div>
  );
}

function PlayerLeaderRow({
  player,
  rank,
  primaryStat,
  secondaryStat,
  detailStat,
}: {
  player: GamePlayerLeader;
  rank: number;
  primaryStat: string;
  secondaryStat: string;
  detailStat: string;
}) {
  return (
    <Link
      href={`/players/${encodeURIComponent(player.player_id)}`}
      className="grid grid-cols-[auto_1fr_auto] items-center gap-3 px-5 py-4 transition hover:bg-neutral-50"
    >
      <div className="relative">
        <PlayerAvatar
          name={player.player_name}
          headshot={player.headshot}
          size="sm"
        />

        <span className="absolute -bottom-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-neutral-900 text-[10px] font-black text-white ring-2 ring-white">
          {rank}
        </span>
      </div>

      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <p className="truncate font-black text-neutral-950">
            {player.player_name}
          </p>

          <TeamBadge team={player.team ?? "NFL"} />
        </div>

        <p className="mt-1 text-xs font-black uppercase tracking-wide text-neutral-500">
          {player.position ? `${player.position} / ` : ""}
          {secondaryStat} / {detailStat}
        </p>
      </div>

      <p className="text-right text-lg font-black text-red-700">
        {primaryStat}
      </p>
    </Link>
  );
}

function TeamHeader({
  team,
  quarterback,
  coach,
  score,
  winner,
  alignment,
}: {
  team: string;
  quarterback: string | null;
  coach: string | null;
  score: number | null;
  winner: boolean;
  alignment: "left" | "right";
}) {
  return (
    <div
      className={[
        "flex items-center justify-between gap-5 px-6 py-8",
        alignment === "right" ? "md:flex-row-reverse md:text-right" : "",
        winner ? "bg-red-50" : "bg-white",
      ].join(" ")}
    >
      <div className="min-w-0 flex-1">
        <TeamIdentity
          team={team}
          label={alignment === "left" ? "Away" : "Home"}
          align={alignment}
          logoSize="lg"
        />
        <div>
          <p className="mt-1 text-sm font-semibold text-neutral-500">
            Quarterback: {quarterback ?? "Unavailable"}
          </p>

          <p className="mt-0.5 text-xs font-semibold text-neutral-400">
            Coach: {coach ?? "Unavailable"}
          </p>
        </div>
      </div>

      <div>
        <p
          className={[
            "text-6xl font-black",
            winner ? "text-red-700" : "text-neutral-950",
          ].join(" ")}
        >
          {score ?? "-"}
        </p>

        {winner && (
          <p className="mt-1 text-center text-xs font-black uppercase tracking-wide text-red-700">
            Winner
          </p>
        )}
      </div>
    </div>
  );
}

function HeaderDetail({
  icon,
  label,
  value,
}: {
  icon: ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="border-b border-neutral-100 px-5 py-4 last:border-b-0 sm:border-r sm:last:border-r-0 lg:border-b-0">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 text-red-700">{icon}</div>

        <div>
          <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
            {label}
          </p>

          <p className="mt-1 font-black text-neutral-900">{value}</p>
        </div>
      </div>
    </div>
  );
}

function SectionHeader({
  eyebrow,
  title,
}: {
  eyebrow: string;
  title: string;
}) {
  return (
    <div className="border-b border-neutral-100 px-5 py-5">
      <p className="text-xs font-black uppercase tracking-wider text-red-700">
        {eyebrow}
      </p>

      <h2 className="mt-1 text-2xl font-black text-neutral-950">
        {title}
      </h2>
    </div>
  );
}

function ScoringPlayCard({
  play,
  awayTeam,
  homeTeam,
}: {
  play: ScoringPlay;
  awayTeam: string;
  homeTeam: string;
}) {
  return (
    <article className="grid gap-4 px-5 py-5 sm:grid-cols-[auto_1fr_auto] sm:items-center">
      <div className="flex h-12 w-12 items-center justify-center bg-red-700 font-black text-white">
        {formatQuarterShort(play.quarter)}
      </div>

      <div>
        <div className="flex flex-wrap items-center gap-2">
          <TeamBadge team={play.scoring_team ?? "NFL"} />

          <span className="text-xs font-black uppercase tracking-wide text-neutral-500">
            {play.game_clock ?? "Clock unavailable"}
          </span>

          <span className="text-xs font-black uppercase tracking-wide text-red-700">
            {getScoringLabel(play)}
          </span>
        </div>

        <p className="mt-2 font-semibold leading-6 text-neutral-800">
          {play.description ?? "Scoring description unavailable."}
        </p>

        {play.touchdown_player_name && (
          <p className="mt-1 text-sm font-black text-red-700">
            Scorer: {play.touchdown_player_name}
          </p>
        )}
      </div>

      <div className="min-w-28 rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 text-center">
        <p className="text-xs font-black uppercase text-neutral-500">
          Score
        </p>

        <p className="mt-1 text-lg font-black text-neutral-950">
          {awayTeam} {play.away_score ?? "-"}
        </p>

        <p className="text-lg font-black text-neutral-950">
          {homeTeam} {play.home_score ?? "-"}
        </p>
      </div>
    </article>
  );
}

function KeyPlayCard({
  play,
  rank,
}: {
  play: KeyPlay;
  rank: number;
}) {
  return (
    <article className="px-5 py-5">
      <div className="flex items-start gap-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-neutral-900 text-white">
          {rank}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Flame size={17} className="text-red-700" />

            <TeamBadge team={play.possession_team ?? "NFL"} />

            <span className="text-xs font-black uppercase text-neutral-500">
              {formatQuarter(play.quarter)}
              {play.game_clock ? ` / ${play.game_clock}` : ""}
            </span>

            <PlayEventBadges play={play} />
          </div>

          <p className="mt-3 font-semibold leading-6 text-neutral-800">
            {play.description ?? "Play description unavailable."}
          </p>

          <div className="mt-3 flex flex-wrap gap-2 text-xs font-black uppercase">
            <span className="bg-red-700 px-3 py-1.5 text-white">
              Impact: {getImpactLabel(play)}
            </span>

            <span className="rounded-full bg-neutral-100 px-3 py-1.5 text-neutral-700">
              EPA: {formatDecimal(play.epa)}
            </span>

            <span className="rounded-full bg-neutral-100 px-3 py-1.5 text-neutral-700">
              WPA: {formatPercentage(play.wpa)}
            </span>

            <span className="rounded-full bg-neutral-100 px-3 py-1.5 text-neutral-700">
              Score: {play.away_score ?? "-"}-
              {play.home_score ?? "-"}
            </span>
          </div>
        </div>
      </div>
    </article>
  );
}

function PlayRow({ play }: { play: Play }) {
  const important =
    play.touchdown ||
    play.interception ||
    play.fumble_lost ||
    play.sack;

  return (
    <article
      className={[
        "grid gap-4 px-5 py-4 sm:grid-cols-[85px_110px_1fr_auto]",
        important ? "bg-red-50" : "bg-white",
      ].join(" ")}
    >
      <div>
        <p className="text-sm font-black text-neutral-950">
          {play.game_clock ?? "-"}
        </p>

        <p className="mt-1 text-xs font-semibold uppercase text-neutral-500">
          {formatQuarterShort(play.quarter)}
        </p>
      </div>

      <div>
        <TeamBadge team={play.possession_team ?? "-"} />

        <p className="mt-2 text-xs font-black uppercase tracking-wide text-neutral-500">
          {formatPlayType(play.play_type)}
        </p>
      </div>

      <div>
        <div className="flex flex-wrap items-center gap-2">
          <DownDistance play={play} />
          <PlayEventBadges play={play} />
        </div>

        <p className="mt-2 text-sm font-semibold leading-6 text-neutral-800">
          {play.description}
        </p>

        <div className="mt-2 flex flex-wrap gap-3 text-xs font-semibold text-neutral-500">
          {play.yards_gained !== null && (
            <span>
              Yards: {formatSignedNumber(play.yards_gained)}
            </span>
          )}

          {play.epa !== null && (
            <span>EPA: {formatDecimal(play.epa)}</span>
          )}

          {play.wpa !== null && (
            <span>WPA: {formatPercentage(play.wpa)}</span>
          )}

          {play.drive_number !== null && (
            <span>Drive {play.drive_number}</span>
          )}
        </div>
      </div>

      <div className="text-right">
        <p className="text-xs font-black uppercase text-neutral-500">
          Score
        </p>

        <p className="mt-1 text-lg font-black text-neutral-950">
          {play.away_score ?? "-"}-{play.home_score ?? "-"}
        </p>
      </div>
    </article>
  );
}

function PlayEventBadges({
  play,
}: {
  play: {
    touchdown: boolean;
    interception: boolean;
    fumble_lost: boolean;
    sack: boolean;
  };
}) {
  return (
    <>
      {play.touchdown && <EventBadge label="Touchdown" />}
      {play.interception && <EventBadge label="Interception" />}
      {play.fumble_lost && <EventBadge label="Fumble Lost" />}
      {play.sack && <EventBadge label="Sack" />}
    </>
  );
}

function EventBadge({ label }: { label: string }) {
  return (
    <span className="bg-red-700 px-2 py-1 text-[10px] font-black uppercase tracking-wide text-white">
      {label}
    </span>
  );
}

function DownDistance({ play }: { play: Play }) {
  if (play.down === null) {
    return null;
  }

  return (
    <span className="rounded-full border border-neutral-300 px-2 py-1 text-[10px] font-black uppercase tracking-wide text-neutral-600">
      {formatDown(play.down)} & {play.yards_to_go ?? "-"}
    </span>
  );
}

function TeamBadge({ team }: { team: string }) {
  return (
    <span className="inline-flex min-w-12 items-center justify-center rounded-full bg-neutral-900 px-2 py-1 text-xs font-black text-white">
      {team}
    </span>
  );
}

function DriveResultBadge({ result }: { result: string }) {
  const normalizedResult = result.toLowerCase();

  const important =
    normalizedResult.includes("touchdown") ||
    normalizedResult.includes("field goal") ||
    normalizedResult.includes("interception") ||
    normalizedResult.includes("fumble");

  return (
    <span
      className={[
        "inline-flex px-3 py-1 text-xs font-black uppercase tracking-wide",
        important
          ? "bg-red-700 text-white"
          : "bg-neutral-100 text-neutral-700",
      ].join(" ")}
    >
      {toTitleCase(result)}
    </span>
  );
}

function EmptySection({ message }: { message: string }) {
  return (
    <div className="p-8 text-center font-semibold text-neutral-500">
      {message}
    </div>
  );
}

function isScoringPlay(play: Play) {
  return (
    play.touchdown ||
    play.field_goal_result === "made" ||
    play.extra_point_result === "good" ||
    play.two_point_conversion_result === "success"
  );
}

function isAdministrativePlay(play: Play) {
  const description = play.description?.toUpperCase() ?? "";

  return (
    description === "GAME" ||
    description.startsWith("END QUARTER") ||
    description.startsWith("END GAME") ||
    description.startsWith("TWO-MINUTE WARNING")
  );
}

function hasAnyGameLeaders(leaders: GameLeadersResponse) {
  return (
    leaders.passing_leaders.length > 0 ||
    leaders.rushing_leaders.length > 0 ||
    leaders.receiving_leaders.length > 0 ||
    leaders.fantasy_leaders.length > 0
  );
}

function getScoringLabel(play: ScoringPlay) {
  const description = play.description?.toLowerCase() ?? "";

  if (play.touchdown) {
    return "Touchdown";
  }

  if (description.includes("safety")) {
    return "Safety";
  }

  if (play.field_goal_result === "made") {
    return "Field Goal";
  }

  if (play.extra_point_result === "good") {
    return "Extra Point";
  }

  if (play.two_point_conversion_result === "success") {
    return "Two-Point Conversion";
  }

  return "Scoring Play";
}

function getImpactLabel(play: KeyPlay) {
  if (play.wpa !== null) {
    return `${formatPercentage(play.wpa)} WPA`;
  }

  return `${formatDecimal(play.epa)} EPA`;
}

function formatGameType(gameType: string) {
  const labels: Record<string, string> = {
    PRE: "Preseason",
    REG: "Regular Season",
    WC: "Wild Card",
    DIV: "Divisional Round",
    CON: "Conference Championship",
    SB: "Super Bowl",
  };

  return labels[gameType] ?? toTitleCase(gameType);
}

function formatGameDate(date: string) {
  return new Intl.DateTimeFormat("en-CA", {
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${date}T12:00:00`));
}

function formatGameTime(time: string) {
  const [hours, minutes] = time.split(":").map(Number);

  const date = new Date();
  date.setHours(hours, minutes, 0, 0);

  return new Intl.DateTimeFormat("en-CA", {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatConditions(game: Game) {
  const parts: string[] = [];

  if (game.roof) {
    parts.push(toTitleCase(game.roof));
  }

  if (game.surface) {
    parts.push(toTitleCase(game.surface));
  }

  if (game.temp !== null) {
    parts.push(`${game.temp} F`);
  }

  if (game.wind !== null) {
    parts.push(`${game.wind} mph wind`);
  }

  return parts.length > 0
    ? parts.join(" / ")
    : "Conditions unavailable";
}

function formatQuarter(quarter: number | null) {
  if (quarter === null || quarter === 0) {
    return "Game";
  }

  if (quarter === 1) return "First Quarter";
  if (quarter === 2) return "Second Quarter";
  if (quarter === 3) return "Third Quarter";
  if (quarter === 4) return "Fourth Quarter";

  return `Overtime ${quarter - 4}`;
}

function formatQuarterShort(quarter: number | null) {
  if (quarter === null || quarter === 0) {
    return "Game";
  }

  if (quarter <= 4) {
    return `Q${quarter}`;
  }

  return `OT${quarter - 4}`;
}

function formatPlayType(playType: string | null) {
  if (!playType) {
    return "Game Event";
  }

  return toTitleCase(playType);
}

function formatDown(down: number) {
  if (down === 1) return "1st";
  if (down === 2) return "2nd";
  if (down === 3) return "3rd";
  if (down === 4) return "4th";

  return down.toString();
}

function formatSignedNumber(value: number) {
  if (value > 0) {
    return `+${value.toFixed(0)}`;
  }

  return value.toFixed(0);
}

function formatWholeNumber(value: number) {
  return value.toFixed(0);
}

function formatDecimal(value: number | null) {
  if (value === null) {
    return "-";
  }

  return value.toFixed(2);
}

function formatPercentage(value: number | null) {
  if (value === null) {
    return "-";
  }

  return `${(value * 100).toFixed(1)}%`;
}

function isGameCompleted(game: Game) {
  return (
    game.away_score !== null &&
    game.home_score !== null
  );
}

function isGameToday(game: Game) {
  const gameDate = new Date(
    `${game.gameday}T12:00:00`,
  );

  const today = new Date();

  return (
    gameDate.getFullYear() === today.getFullYear() &&
    gameDate.getMonth() === today.getMonth() &&
    gameDate.getDate() === today.getDate()
  );
}

function formatRefreshTime(date: Date) {
  return new Intl.DateTimeFormat("en-CA", {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  }).format(date);
}

function toTitleCase(value: string) {
  return value
    .replaceAll("_", " ")
    .split(" ")
    .filter(Boolean)
    .map(
      (word) =>
        word.charAt(0).toUpperCase() +
        word.slice(1).toLowerCase(),
    )
    .join(" ");
}
