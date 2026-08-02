"use client";

import type { ReactNode } from "react";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import Link from "next/link";
import {
  CalendarDays,
  ChevronDown,
  MapPin,
  RefreshCw,
  RotateCcw,
} from "lucide-react";

import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
} from "@/components/platform-ui";
import { TeamIdentity } from "@/components/team-identity";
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
  result: number | null;
  total: number | null;
  overtime: boolean;

  away_rest: number | null;
  home_rest: number | null;

  away_moneyline: number | null;
  home_moneyline: number | null;
  spread_line: number | null;
  total_line: number | null;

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

type GamesResponse = {
  page: number;
  page_size: number;
  total_games: number;
  total_pages: number;
  games: Game[];
};

type Team = {
  team_abbr: string;
  team_name: string;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;

const SEASON_OPTIONS = [2025, 2026];

const GAME_TYPE_OPTIONS = [
  { value: "REG", label: "Regular Season" },
  { value: "PRE", label: "Preseason" },
  { value: "POST", label: "Postseason" },
];

const WEEK_OPTIONS_BY_GAME_TYPE: Record<string, number[]> = {
  PRE: [1, 2, 3, 4],
  REG: Array.from(
    { length: 18 },
    (_, index) => index + 1,
  ),
  POST: [19, 20, 21, 22],
};

const GAMES_PAGE_SIZE = "500";
const GAMES_REFRESH_INTERVAL_MS = 60_000;

export default function GamesPage() {
  const [season, setSeason] = useState("2025");
  const [week, setWeek] = useState("");
  const [gameType, setGameType] = useState("REG");
  const [selectedTeam, setSelectedTeam] = useState("");

  const [games, setGames] = useState<Game[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);

  const [totalGames, setTotalGames] = useState(0);

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isLoadingTeams, setIsLoadingTeams] = useState(true);

  const [error, setError] = useState("");
  const [lastRefreshedAt, setLastRefreshedAt] =
    useState<Date | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadTeams() {
      if (!API_BASE_URL) {
        setError(
          "The frontend API address is not configured.",
        );
        setIsLoadingTeams(false);
        return;
      }

      try {
        const response = await fetch(
          `${API_BASE_URL}/teams`,
          {
            signal: controller.signal,
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error(
            `Team request failed with status ${response.status}.`,
          );
        }

        const data: Team[] = await response.json();

        setTeams(
          [...data].sort(
            (firstTeam, secondTeam) =>
              firstTeam.team_name.localeCompare(
                secondTeam.team_name,
              ),
          ),
        );
      } catch (requestError) {
        if (
          requestError instanceof DOMException &&
          requestError.name === "AbortError"
        ) {
          return;
        }

        console.error(requestError);
        setError("Team filters could not be loaded.");
      } finally {
        setIsLoadingTeams(false);
      }
    }

    void loadTeams();

    return () => {
      controller.abort();
    };
  }, []);

  const loadGames = useCallback(
    async (showLoading = true) => {
      if (!API_BASE_URL) {
        setError(
          "The frontend API address is not configured.",
        );
        setIsLoading(false);
        return;
      }

      if (showLoading) {
        setIsLoading(true);
      } else {
        setIsRefreshing(true);
      }

      try {
        const parameters = new URLSearchParams({
          season,
          game_type: gameType,
          page: "1",
          page_size: GAMES_PAGE_SIZE,
        });

        if (week) {
          parameters.set("week", week);
        }

        if (selectedTeam) {
          parameters.set("team", selectedTeam);
        }

        const response = await fetch(
          `${API_BASE_URL}/games?${parameters.toString()}`,
          {
            cache: "no-store",
          },
        );

        if (!response.ok) {
          throw new Error(
            `Games request failed with status ${response.status}.`,
          );
        }

        const data: GamesResponse =
          await response.json();

        const sortedGames = [...data.games].sort(
          (firstGame, secondGame) => {
            const firstDate =
              createGameDate(firstGame).getTime();

            const secondDate =
              createGameDate(secondGame).getTime();

            return firstDate - secondDate;
          },
        );

        setGames(sortedGames);
        setTotalGames(data.total_games);
        setLastRefreshedAt(new Date());
        setError("");
      } catch (requestError) {
        console.error(requestError);

        /*
         * Preserve the existing game cards during a silent
         * background refresh. Only clear the data when the
         * initial/filter-changing request fails.
         */
        if (showLoading) {
          setGames([]);
          setTotalGames(0);
        }

        setError(
          "Games could not be loaded. Make sure FastAPI is running.",
        );
      } finally {
        if (showLoading) {
          setIsLoading(false);
        } else {
          setIsRefreshing(false);
        }
      }
    },
    [season, week, gameType, selectedTeam],
  );

  useEffect(() => {
    const initialLoadTimer = window.setTimeout(() => {
      void loadGames(true);
    }, 0);

    return () => {
      window.clearTimeout(initialLoadTimer);
    };
  }, [loadGames]);

  useAutoRefresh({
    enabled: true,
    intervalMs: GAMES_REFRESH_INTERVAL_MS,
    onRefresh: () => loadGames(false),
    refreshWhenTabBecomesVisible: true,
  });

  const completedGames = useMemo(
    () =>
      games.filter((game) =>
        isGameCompleted(game),
      ),
    [games],
  );

  const upcomingGames = useMemo(
    () =>
      games.filter(
        (game) => !isGameCompleted(game),
      ),
    [games],
  );

  const weekOptions =
    WEEK_OPTIONS_BY_GAME_TYPE[gameType] ??
    WEEK_OPTIONS_BY_GAME_TYPE.REG;

  function changeGameType(nextGameType: string) {
    setGameType(nextGameType);
    setWeek("");
  }

  function resetFilters() {
    setSeason("2025");
    setWeek("");
    setGameType("REG");
    setSelectedTeam("");
  }

  return (
    <section className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="NFL Schedule"
        title="Games"
        description="Review NFL schedules, completed results, quarterbacks, venues, and matchup information."
      />

      <div className="surface mt-5 p-5">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <FilterSelect
            label="Season"
            value={season}
            onChange={setSeason}
          >
            {SEASON_OPTIONS.map((seasonOption) => (
              <option
                key={seasonOption}
                value={seasonOption}
              >
                {seasonOption}
              </option>
            ))}
          </FilterSelect>

          <FilterSelect
            label="Season type"
            value={gameType}
            onChange={changeGameType}
          >
            {GAME_TYPE_OPTIONS.map((option) => (
              <option
                key={option.value}
                value={option.value}
              >
                {option.label}
              </option>
            ))}
          </FilterSelect>

          <FilterSelect
            label="Week"
            value={week}
            onChange={setWeek}
          >
            <option value="">All weeks</option>

            {weekOptions.map((weekNumber) => (
              <option
                key={weekNumber}
                value={weekNumber}
              >
                {formatWeekOption(
                  gameType,
                  weekNumber,
                )}
              </option>
            ))}
          </FilterSelect>

          <FilterSelect
            label="Team"
            value={selectedTeam}
            disabled={isLoadingTeams}
            onChange={setSelectedTeam}
          >
            <option value="">
              {isLoadingTeams
                ? "Loading teams..."
                : "All teams"}
            </option>

            {teams.map((team) => (
              <option
                key={team.team_abbr}
                value={team.team_abbr}
              >
                {team.team_name}
              </option>
            ))}
          </FilterSelect>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 bg-white px-4 py-2 text-sm font-black uppercase text-neutral-700 transition hover:bg-neutral-100"
          >
            <RotateCcw size={17} />
            Reset filters
          </button>

          <div className="flex items-center gap-2 text-xs font-semibold text-neutral-500">
            <RefreshCw
              size={15}
              className={
                isRefreshing
                  ? "animate-spin text-red-700"
                  : ""
              }
            />

            <span>
              {isRefreshing
                ? "Refreshing games..."
                : lastRefreshedAt
                  ? `Automatically refreshed at ${formatRefreshTime(
                      lastRefreshedAt,
                    )}`
                  : "Games refresh automatically every 60 seconds"}
            </span>
          </div>
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <ErrorState message={error} />
        </div>
      )}

      {isLoading && (
        <div className="mt-6">
          <LoadingState label="Loading games..." />
        </div>
      )}

      {!isLoading &&
        !error &&
        games.length === 0 && (
          <div className="mt-6">
            <EmptyState
              message={`No ${formatGameType(
                gameType,
              ).toLowerCase()} games matched these filters. Try all weeks or another season.`}
            />
          </div>
        )}

      {!isLoading &&
        games.length > 0 && (
          <>
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-black uppercase tracking-wider text-red-700">
                  {season} season
                </p>

                <h2 className="mt-1 text-2xl font-black text-neutral-950">
                  {formatGameType(gameType)} /{" "}
                  {week
                    ? formatWeekOption(
                        gameType,
                        Number(week),
                      )
                    : "All Weeks"}{" "}
                  Matchups
                </h2>
              </div>

              <span className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-black text-white shadow-sm">
                {totalGames} game
                {totalGames === 1 ? "" : "s"}
              </span>
            </div>

            {upcomingGames.length > 0 && (
              <GameSection
                title="Upcoming Games"
                games={upcomingGames}
              />
            )}

            {completedGames.length > 0 && (
              <GameSection
                title="Completed Games"
                games={completedGames}
              />
            )}
          </>
        )}
    </section>
  );
}

function GameSection({
  title,
  games,
}: {
  title: string;
  games: Game[];
}) {
  return (
    <div className="mt-6">
      <h2 className="border-b border-neutral-300 pb-2 text-xl font-black text-neutral-950">
        {title}
      </h2>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        {games.map((game) => (
          <Link
            key={game.game_id}
            href={`/games/${game.game_id}`}
            className="block"
          >
            <GameCard game={game} />
          </Link>
        ))}
      </div>
    </div>
  );
}

function GameCard({ game }: { game: Game }) {
  const completed = isGameCompleted(game);

  const awayWon =
    completed &&
    game.away_score !== null &&
    game.home_score !== null &&
    game.away_score > game.home_score;

  const homeWon =
    completed &&
    game.away_score !== null &&
    game.home_score !== null &&
    game.home_score > game.away_score;

  return (
    <article className="surface h-full overflow-hidden transition hover:-translate-y-0.5 hover:border-red-200 hover:shadow-md">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-100 bg-neutral-900 px-5 py-3 text-white">
        <div className="flex items-center gap-2">
          <CalendarDays
            size={17}
            className="text-red-400"
          />

          <div>
            <p className="text-sm font-black">
              {game.weekday},{" "}
              {formatGameDate(game.gameday)}
            </p>

            <p className="mt-0.5 text-xs font-semibold uppercase tracking-wide text-neutral-400">
              {formatGameType(game.game_type)} /{" "}
              {formatWeekOption(
                game.game_type,
                game.week,
              )}
            </p>
          </div>
        </div>

        <span
          className={[
            "px-3 py-1 text-xs font-black uppercase tracking-wide",
            completed
              ? "rounded-full bg-white text-neutral-950"
              : "rounded-full bg-red-700 text-white",
          ].join(" ")}
        >
          {completed
            ? "Final"
            : formatGameTime(game.gametime)}
          {game.overtime ? " / OT" : ""}
        </span>
      </header>

      <div className="divide-y divide-neutral-100">
        <TeamScoreRow
          team={game.away_team}
          quarterback={game.away_qb_name}
          score={game.away_score}
          winner={awayWon}
          label="Away"
        />

        <TeamScoreRow
          team={game.home_team}
          quarterback={game.home_qb_name}
          score={game.home_score}
          winner={homeWon}
          label="Home"
        />
      </div>

      <div className="grid gap-4 border-t border-neutral-100 bg-neutral-50 px-5 py-4 sm:grid-cols-2">
        <div className="flex items-start gap-2">
          <MapPin
            size={17}
            className="mt-0.5 shrink-0 text-red-700"
          />

          <div>
            <p className="font-black text-neutral-900">
              {game.stadium ??
                "Venue unavailable"}
            </p>

            <p className="mt-0.5 text-xs font-semibold uppercase tracking-wide text-neutral-500">
              {formatLocation(game.location)}
            </p>
          </div>
        </div>

        <div className="sm:text-right">
          <p className="font-black capitalize text-neutral-900">
            {formatVenueConditions(
              game.roof,
              game.surface,
            )}
          </p>

          <p className="mt-0.5 text-xs font-semibold uppercase tracking-wide text-neutral-500">
            {game.div_game
              ? "Divisional Matchup"
              : "Non-Divisional Matchup"}
          </p>
        </div>
      </div>

      <footer className="flex items-center justify-between border-t border-neutral-100 px-5 py-3">
        <p className="text-xs font-semibold text-neutral-500">
          {game.away_coach ??
            "Away coach unavailable"}
          {" vs. "}
          {game.home_coach ??
            "Home coach unavailable"}
        </p>

        <span className="text-xs font-black uppercase tracking-wide text-red-700">
          View Game
        </span>
      </footer>
    </article>
  );
}

function TeamScoreRow({
  team,
  quarterback,
  score,
  winner,
  label,
}: {
  team: string;
  quarterback: string | null;
  score: number | null;
  winner: boolean;
  label: string;
}) {
  return (
    <div
      className={[
        "flex items-center justify-between gap-4 px-5 py-5",
        winner ? "bg-red-50" : "bg-white",
      ].join(" ")}
    >
      <div className="min-w-0 flex-1">
        <TeamIdentity
          team={team}
          label={label}
        />

        <p className="mt-2 text-sm font-semibold text-neutral-500">
          {quarterback
            ? `Quarterback: ${quarterback}`
            : "Quarterback unavailable"}
        </p>
      </div>

      <div className="text-right">
        <p
          className={[
            "text-4xl font-black",
            winner
              ? "text-red-700"
              : "text-neutral-950",
          ].join(" ")}
        >
          {score ?? "-"}
        </p>

        {winner && (
          <p className="mt-1 text-xs font-black uppercase tracking-wide text-red-700">
            Winner
          </p>
        )}
      </div>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  disabled = false,
  children,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>

      <div className="relative">
        <select
          value={value}
          disabled={disabled}
          onChange={(event) =>
            onChange(event.target.value)
          }
          className="field-control appearance-none px-4 py-3 pr-10 font-semibold disabled:opacity-60"
        >
          {children}
        </select>

        <ChevronDown
          size={18}
          className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-neutral-500"
        />
      </div>
    </div>
  );
}

function createGameDate(game: Game) {
  const time = game.gametime ?? "00:00:00";

  return new Date(`${game.gameday}T${time}`);
}

function isGameCompleted(game: Game) {
  return (
    game.away_score !== null &&
    game.home_score !== null
  );
}

function formatGameDate(date: string) {
  return new Intl.DateTimeFormat("en-CA", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(
    new Date(`${date}T12:00:00`),
  );
}

function formatGameTime(time: string | null) {
  if (!time) {
    return "Time TBD";
  }

  const [hours, minutes] = time
    .split(":")
    .map(Number);

  const gameTime = new Date();

  gameTime.setHours(
    hours,
    minutes,
    0,
    0,
  );

  return new Intl.DateTimeFormat("en-CA", {
    hour: "numeric",
    minute: "2-digit",
  }).format(gameTime);
}

function formatRefreshTime(date: Date) {
  return new Intl.DateTimeFormat("en-CA", {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  }).format(date);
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

  return labels[gameType] ?? gameType;
}

function formatWeekOption(
  gameType: string,
  week: number,
) {
  if (
    gameType === "PRE" &&
    week === 0
  ) {
    return "Hall of Fame";
  }

  return `Week ${week}`;
}

function formatLocation(
  location: string | null,
) {
  if (!location) {
    return "Location Unavailable";
  }

  if (
    location.toLowerCase() === "home"
  ) {
    return "Home Venue";
  }

  if (
    location.toLowerCase() === "neutral"
  ) {
    return "Neutral Site";
  }

  return toTitleCase(location);
}

function formatVenueConditions(
  roof: string | null,
  surface: string | null,
) {
  const formattedRoof = roof
    ? toTitleCase(roof)
    : "Roof Unavailable";

  const formattedSurface = surface
    ? toTitleCase(surface)
    : "Surface Unavailable";

  return `${formattedRoof} / ${formattedSurface}`;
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
