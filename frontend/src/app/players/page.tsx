"use client";

import Link from "next/link";
import {
  FormEvent,
  useCallback,
  useEffect,
  useState,
} from "react";
import {
  LoaderCircle,
  RotateCcw,
  Search,
} from "lucide-react";

import PlayerAvatar from "@/components/player-avatar";
import { PlayerInjuryStatus } from "@/components/player-injury";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import { EmptyState, ErrorState, PageHeader } from "@/components/platform-ui";
import { TeamBadge } from "@/components/team-identity";
import type {
  PaginatedPlayersResponse,
  Player,
  Team,
} from "@/types/api";

type SearchPlayersOptions = {
  signal?: AbortSignal;
  requireFilter?: boolean;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;
const AUTOCOMPLETE_DELAY = 300;
const MAXIMUM_NAME_LENGTH = 80;
const MINIMUM_NAME_LENGTH = 2;

const POSITION_OPTIONS = [
  { value: "QB", label: "Quarterback" },
  { value: "RB", label: "Running Back" },
  { value: "FB", label: "Fullback" },
  { value: "WR", label: "Wide Receiver" },
  { value: "TE", label: "Tight End" },
  { value: "DST", label: "Team Defense" },
  { value: "K", label: "Kicker" },
  { value: "P", label: "Punter" },
  { value: "DE", label: "Defensive End" },
  { value: "DT", label: "Defensive Tackle" },
  { value: "LB", label: "Linebacker" },
  { value: "CB", label: "Cornerback" },
  { value: "S", label: "Safety" },
];

export default function PlayersPage() {
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedTeam, setSelectedTeam] = useState("");
  const [selectedPosition, setSelectedPosition] = useState("");

  const [players, setPlayers] = useState<Player[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);

  const [totalPlayers, setTotalPlayers] = useState(0);
  const [hasSearched, setHasSearched] = useState(false);

  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingTeams, setIsLoadingTeams] = useState(true);

  const [error, setError] = useState("");

  useEffect(() => {
    async function loadTeams() {
      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        setIsLoadingTeams(false);
        return;
      }

      try {
        const response = await fetch(`${API_BASE_URL}/teams`);

        if (!response.ok) {
          throw new Error(
            `Team request failed with status ${response.status}.`,
          );
        }

        const teamData: Team[] = await response.json();

        const sortedTeams = [...teamData].sort(
          (firstTeam, secondTeam) =>
            firstTeam.team_name.localeCompare(
              secondTeam.team_name,
            ),
        );

        setTeams(sortedTeams);
      } catch (requestError) {
        console.error(requestError);
        setError("Team filters could not be loaded.");
      } finally {
        setIsLoadingTeams(false);
      }
    }

    loadTeams();
  }, []);

  const loadPlayers = useCallback(
    async ({
      signal,
      requireFilter = true,
    }: SearchPlayersOptions = {}) => {
      const cleanedSearchTerm = searchTerm.trim();

      const hasName =
        cleanedSearchTerm.length >= MINIMUM_NAME_LENGTH;

      if (cleanedSearchTerm.length > MAXIMUM_NAME_LENGTH) {
        setPlayers([]);
        setTotalPlayers(0);
        setHasSearched(false);
        setError(
          `Player name must be ${MAXIMUM_NAME_LENGTH} characters or fewer.`,
        );
        return;
      }

      const hasAnyFilter =
        hasName || Boolean(selectedTeam) || Boolean(selectedPosition);

      if (requireFilter && !hasAnyFilter) {
        setPlayers([]);
        setTotalPlayers(0);
        setHasSearched(false);

        if (cleanedSearchTerm.length === 1) {
          setError(
            `Enter at least ${MINIMUM_NAME_LENGTH} letters to search by name.`,
          );
        } else {
          setError(
            "Enter a player name or choose at least one filter.",
          );
        }

        return;
      }

      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        return;
      }

      setIsLoading(true);
      setHasSearched(true);
      setError("");

      try {
        const parameters = new URLSearchParams({
          season: ACTIVE_SEASON.toString(),
          page: "1",
          page_size: "50",
          include_team_defenses: "true",
        });

        if (hasName) {
          parameters.set("search", cleanedSearchTerm);
        }

        if (selectedTeam) {
          parameters.set("team", selectedTeam);
        }

        if (selectedPosition) {
          parameters.set("position", selectedPosition);
        }

        const response = await fetch(
          `${API_BASE_URL}/players?${parameters.toString()}`,
          { signal },
        );

        if (!response.ok) {
          throw new Error(
            `Player search failed with status ${response.status}.`,
          );
        }

        const data: PaginatedPlayersResponse =
          await response.json();

        setPlayers(data.players);
        setTotalPlayers(data.total_players);
      } catch (requestError) {
        if (
          requestError instanceof DOMException &&
          requestError.name === "AbortError"
        ) {
          return;
        }

        console.error(requestError);

        setPlayers([]);
        setTotalPlayers(0);
        setError(
          "Player data could not be loaded. Make sure FastAPI is running.",
        );
      } finally {
        if (!signal?.aborted) {
          setIsLoading(false);
        }
      }
    },
    [searchTerm, selectedTeam, selectedPosition],
  );

  /*
   * Autocomplete effect:
   *
   * - waits until two letters have been entered
   * - waits another 300 ms after the user stops typing
   * - calls FastAPI automatically
   * - cancels an older search when the input changes
   */
  useEffect(() => {
    const cleanedSearchTerm = searchTerm.trim();

    const hasSearchableName =
      cleanedSearchTerm.length >= MINIMUM_NAME_LENGTH;

    const hasSelectedFilter =
      Boolean(selectedTeam) || Boolean(selectedPosition);

    if (!hasSearchableName && !hasSelectedFilter) {
      const clearTimer = window.setTimeout(() => {
        setPlayers([]);
        setTotalPlayers(0);
        setHasSearched(false);
        setIsLoading(false);

        if (cleanedSearchTerm.length < MINIMUM_NAME_LENGTH) {
          setError("");
        }
      }, 0);

      return () => {
        window.clearTimeout(clearTimer);
      };
    }

    const controller = new AbortController();

    const timer = window.setTimeout(() => {
      loadPlayers({
        signal: controller.signal,
        requireFilter: false,
      });
    }, AUTOCOMPLETE_DELAY);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [
    searchTerm,
    selectedTeam,
    selectedPosition,
    loadPlayers,
  ]);

  async function submitSearch(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    await loadPlayers();
  }

  function resetFilters() {
    setSearchTerm("");
    setSelectedTeam("");
    setSelectedPosition("");

    setPlayers([]);
    setTotalPlayers(0);
    setHasSearched(false);
    setIsLoading(false);
    setError("");
  }

  return (
    <section className="mx-auto max-w-6xl">
      <PageHeader
        eyebrow="Player Database"
        title="Player and Defense Search"
        description="Start typing a player name, NFL team, or team defense and filter by team or position."
      />

      <form
        onSubmit={submitSearch}
        className="surface mt-5 p-5"
      >
        <div className="grid gap-4 lg:grid-cols-[2fr_1fr_1fr]">
          <div>
            <label
              htmlFor="player-search"
              className="mb-2 block text-sm font-black text-neutral-700"
            >
              Player or team defense
            </label>

            <div className="relative">
              <Search
                size={20}
                className="absolute left-4 top-1/2 -translate-y-1/2 text-neutral-500"
              />

              <input
                id="player-search"
                type="search"
                value={searchTerm}
                autoComplete="off"
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
                placeholder="Start typing Josh Allen, Chiefs, Dolphins defense..."
                className="field-control py-3 pl-12 pr-12 font-semibold placeholder:font-normal placeholder:text-neutral-500"
              />

              {isLoading && (
                <LoaderCircle
                  size={20}
                  className="absolute right-4 top-1/2 -translate-y-1/2 animate-spin text-red-700"
                />
              )}
            </div>

            <p className="mt-2 text-xs font-semibold text-neutral-500">
              Suggestions include players and fantasy team
              defenses after entering at least two letters.
            </p>
          </div>

          <div>
            <label
              htmlFor="team-filter"
              className="mb-2 block text-sm font-black text-neutral-700"
            >
              Team
            </label>

            <select
              id="team-filter"
              value={selectedTeam}
              disabled={isLoadingTeams}
              onChange={(event) =>
                setSelectedTeam(event.target.value)
              }
              className="field-control px-4 py-3 font-semibold disabled:opacity-60"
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
            </select>
          </div>

          <div>
            <label
              htmlFor="position-filter"
              className="mb-2 block text-sm font-black text-neutral-700"
            >
              Position
            </label>

            <select
              id="position-filter"
              value={selectedPosition}
              onChange={(event) =>
                setSelectedPosition(event.target.value)
              }
              className="field-control px-4 py-3 font-semibold"
            >
              <option value="">All positions</option>

              {POSITION_OPTIONS.map((position) => (
                <option
                  key={position.value}
                  value={position.value}
                >
                  {position.label} ({position.value})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-5 flex flex-col gap-3 sm:flex-row">
          <button
            type="submit"
            disabled={isLoading}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-red-700 px-6 py-3 font-black uppercase tracking-wide text-white shadow-sm shadow-red-900/20 transition hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLoading ? (
              <LoaderCircle
                className="animate-spin"
                size={19}
              />
            ) : (
              <Search size={19} />
            )}

            {isLoading
              ? "Searching..."
              : "Search"}
          </button>

          <button
            type="button"
            onClick={resetFilters}
            disabled={isLoading}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-neutral-300 bg-white px-6 py-3 font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100 disabled:opacity-60"
          >
            <RotateCcw size={18} />
            Reset
          </button>
        </div>
      </form>

      {error && (
        <div className="mt-4">
          <ErrorState message={error} />
        </div>
      )}

      {!error && totalPlayers > 0 && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-semibold text-neutral-600">
            Found {totalPlayers} matching result
            {totalPlayers === 1 ? "" : "s"}.
          </p>

          {totalPlayers > players.length && (
            <p className="text-xs font-semibold text-neutral-500">
              Showing the first {players.length} results.
            </p>
          )}
        </div>
      )}

      <div className="mt-4 grid gap-2">
        {players.map((player) => (
          <Link
            key={player.gsis_id}
            href={`/players/${player.gsis_id}`}
            className="surface flex items-center gap-4 p-4 transition hover:border-red-200 hover:shadow-md"
          >
            <PlayerAvatar
              name={player.display_name}
              headshot={player.headshot}
              size="md"
            />

            <div className="min-w-0 flex-1">
              <h2 className="truncate text-lg font-black text-neutral-950">
                {player.display_name}
              </h2>

              <p className="mt-1 text-sm font-semibold text-neutral-700">
                {player.position ?? "Unknown position"}
                {" / "}
                <TeamBadge team={player.latest_team} showName />
                {player.jersey_number !== null &&
                player.position !== "DST"
                  ? ` / #${player.jersey_number}`
                  : ""}
              </p>
              <div className="mt-2">
                {player.position !== "DST" && <PlayerInjuryStatus injury={player.injury} />}
                <ByeWeekBadge
                  byeWeek={player.bye_week}
                />
              </div>

              <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-neutral-500">
                {player.college_name ??
                  (player.position === "DST"
                    ? "Team defense"
                    : "College unavailable")}
                {" / "}
                ID: {player.gsis_id}
              </p>
            </div>

            <span className="hidden text-sm font-black uppercase text-red-700 sm:block">
              {player.position === "DST"
                ? "View Defense"
                : "View Profile"}
            </span>
          </Link>
        ))}
      </div>

      {!isLoading &&
        !error &&
        hasSearched &&
        totalPlayers === 0 && (
          <div className="mt-4">
            <EmptyState message="No players or team defenses matched those filters." />
          </div>
        )}
    </section>
  );
}
