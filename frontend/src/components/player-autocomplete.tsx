"use client";

import {
  FormEvent,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { LoaderCircle, Search, X } from "lucide-react";
import PlayerAvatar from "@/components/player-avatar";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import { TeamBadge } from "@/components/team-identity";

export type AutocompletePlayer = {
  gsis_id: string;
  display_name: string;
  position: string | null;
  latest_team: string | null;
  jersey_number: number | null;
  headshot: string | null;
  college_name: string | null;
  bye_week: number | null;
};

type PlayerSearchResponse = {
  players: AutocompletePlayer[];
};

type PlayerAutocompleteProps = {
  label: string;
  placeholder: string;
  selectedPlayer: AutocompletePlayer | null;
  onSelect: (player: AutocompletePlayer) => void;
  onClear: () => void;
  disabled?: boolean;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;
const AUTOCOMPLETE_DELAY = 250;
const MAXIMUM_SEARCH_LENGTH = 80;
const MINIMUM_SEARCH_LENGTH = 2;

export default function PlayerAutocomplete({
  label,
  placeholder,
  selectedPlayer,
  onSelect,
  onClear,
  disabled = false,
}: PlayerAutocompleteProps) {
  const [searchTerm, setSearchTerm] = useState("");
  const [results, setResults] = useState<AutocompletePlayer[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);
  const latestSearchId = useRef(0);

  const loadPlayers = useCallback(
    async ({
      signal,
      requireSearchableInput = true,
    }: {
      signal?: AbortSignal;
      requireSearchableInput?: boolean;
    } = {}) => {
      if (disabled) {
        return;
      }

      const cleanedSearchTerm = searchTerm.trim();

      if (!cleanedSearchTerm) {
        setResults([]);
        setHasSearched(false);
        setSearchError(requireSearchableInput ? "Enter a player name." : "");
        return;
      }

      if (cleanedSearchTerm.length > MAXIMUM_SEARCH_LENGTH) {
        setResults([]);
        setHasSearched(false);
        setSearchError(
          `Search must be ${MAXIMUM_SEARCH_LENGTH} characters or fewer.`,
        );
        return;
      }

      if (cleanedSearchTerm.length < MINIMUM_SEARCH_LENGTH) {
        setResults([]);
        setHasSearched(false);
        setSearchError(
          requireSearchableInput
            ? `Enter at least ${MINIMUM_SEARCH_LENGTH} letters.`
            : "",
        );
        return;
      }

      if (!API_BASE_URL) {
        setSearchError("The frontend API address is not configured.");
        return;
      }

      const searchId = latestSearchId.current + 1;
      latestSearchId.current = searchId;
      setIsSearching(true);
      setHasSearched(true);
      setSearchError("");

      try {
        const parameters = new URLSearchParams({
          search: cleanedSearchTerm,
          season: ACTIVE_SEASON.toString(),
          page: "1",
          page_size: "10",
        });

        const response = await fetch(
          `${API_BASE_URL}/players?${parameters.toString()}`,
          { signal },
        );

        if (!response.ok) {
          throw new Error(
            `Player search failed with status ${response.status}.`,
          );
        }

        const data: PlayerSearchResponse = await response.json();

        if (latestSearchId.current !== searchId) {
          return;
        }

        setResults(data.players);
      } catch (requestError) {
        if (
          requestError instanceof DOMException &&
          requestError.name === "AbortError"
        ) {
          return;
        }

        console.error(requestError);

        if (latestSearchId.current !== searchId) {
          return;
        }

        setResults([]);
        setSearchError(
          "Players could not be loaded. Make sure FastAPI is running.",
        );
      } finally {
        if (!signal?.aborted && latestSearchId.current === searchId) {
          setIsSearching(false);
        }
      }
    },
    [disabled, searchTerm],
  );

  useEffect(() => {
    if (disabled || selectedPlayer) {
      const clearTimer = window.setTimeout(() => {
        latestSearchId.current += 1;
        setIsSearching(false);
      }, 0);

      return () => {
        window.clearTimeout(clearTimer);
      };
    }

    const cleanedSearchTerm = searchTerm.trim();

    if (!cleanedSearchTerm) {
      const clearTimer = window.setTimeout(() => {
        latestSearchId.current += 1;
        setResults([]);
        setHasSearched(false);
        setSearchError("");
        setIsSearching(false);
      }, 0);

      return () => {
        window.clearTimeout(clearTimer);
      };
    }

    if (cleanedSearchTerm.length < MINIMUM_SEARCH_LENGTH) {
      const clearTimer = window.setTimeout(() => {
        latestSearchId.current += 1;
        setResults([]);
        setHasSearched(false);
        setSearchError("");
        setIsSearching(false);
      }, 0);

      return () => {
        window.clearTimeout(clearTimer);
      };
    }

    if (cleanedSearchTerm.length > MAXIMUM_SEARCH_LENGTH) {
      const clearTimer = window.setTimeout(() => {
        latestSearchId.current += 1;
        setResults([]);
        setHasSearched(false);
        setSearchError(
          `Search must be ${MAXIMUM_SEARCH_LENGTH} characters or fewer.`,
        );
        setIsSearching(false);
      }, 0);

      return () => {
        window.clearTimeout(clearTimer);
      };
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      loadPlayers({
        signal: controller.signal,
        requireSearchableInput: false,
      });
    }, AUTOCOMPLETE_DELAY);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [disabled, loadPlayers, searchTerm, selectedPlayer]);

  async function searchPlayers(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await loadPlayers();
  }

  function selectPlayer(player: AutocompletePlayer) {
    if (disabled) {
      return;
    }

    latestSearchId.current += 1;
    onSelect(player);
    setResults([]);
    setSearchTerm("");
    setHasSearched(false);
    setSearchError("");
  }

  if (selectedPlayer) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50/40 p-4">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              {label}
            </p>
            <p className="mt-1 text-xs font-semibold text-neutral-500">
              Selected player
            </p>
          </div>

          <button
            type="button"
            onClick={onClear}
            disabled={disabled}
            aria-label={`Remove ${selectedPlayer.display_name}`}
            className="rounded-lg p-2 text-neutral-400 transition hover:bg-white hover:text-red-600 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <X size={19} />
          </button>
        </div>

        <div className="mt-4 flex items-center gap-4">
          <PlayerAvatar
            name={selectedPlayer.display_name}
            headshot={selectedPlayer.headshot}
            size="md"
          />

          <div className="min-w-0">
            <h2 className="truncate text-xl font-black text-neutral-950">
              {selectedPlayer.display_name}
            </h2>
            <p className="mt-1 text-sm font-semibold text-neutral-600">
              {selectedPlayer.position ?? "Unknown position"}
              {" / "}
              <TeamBadge team={selectedPlayer.latest_team} />
              {selectedPlayer.jersey_number !== null
                ? ` / #${selectedPlayer.jersey_number}`
                : ""}
            </p>
            <div className="mt-2">
              <ByeWeekBadge
                byeWeek={selectedPlayer.bye_week}
              />
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>

      <form onSubmit={searchPlayers} className="flex gap-2">
        <div className="relative flex-1">
          <Search
            size={18}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-500"
          />

          <input
            type="search"
            value={searchTerm}
            disabled={disabled}
            onChange={(event) => setSearchTerm(event.target.value)}
            placeholder={placeholder}
            className="field-control py-3 pl-10 pr-3 font-semibold placeholder:font-normal placeholder:text-neutral-500 disabled:cursor-not-allowed disabled:opacity-60"
          />
        </div>

        <button
          type="submit"
          disabled={disabled || isSearching}
          className="rounded-lg bg-neutral-900 px-4 py-3 font-semibold text-white transition hover:bg-neutral-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSearching ? (
            <LoaderCircle className="animate-spin" size={19} />
          ) : (
            <Search size={19} />
          )}
        </button>
      </form>

      {searchError && (
        <p className="mt-3 text-sm font-semibold text-red-600">
          {searchError}
        </p>
      )}

      <div className="mt-4 max-h-80 space-y-2 overflow-y-auto">
        {results.map((player) => (
          <button
            key={player.gsis_id}
            type="button"
            onClick={() => selectPlayer(player)}
            disabled={disabled}
            className="flex w-full items-center gap-3 rounded-lg border border-neutral-200 bg-white p-3 text-left transition hover:border-red-200 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <PlayerAvatar
              name={player.display_name}
              headshot={player.headshot}
              size="sm"
            />

            <div className="min-w-0">
              <p className="truncate font-black text-neutral-950">
                {player.display_name}
              </p>

              <p className="text-xs font-semibold text-neutral-500">
                {player.position ?? "Unknown"}
                {" / "}
                <TeamBadge team={player.latest_team} />
              </p>
              <div className="mt-2">
                <ByeWeekBadge
                  byeWeek={player.bye_week}
                />
              </div>
            </div>
          </button>
        ))}
      </div>

      {hasSearched &&
        !isSearching &&
        !searchError &&
        results.length === 0 && (
          <p className="mt-4 text-sm text-neutral-500">
            No players matched that search.
          </p>
        )}
    </div>
  );
}
