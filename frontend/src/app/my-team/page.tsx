"use client";

import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  Plus,
  RotateCcw,
  Search,
  ShieldCheck,
  Trash2,
  Users,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import PlayerAvatar from "@/components/player-avatar";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import { PageHeader } from "@/components/platform-ui";
import {
  createFantasyLeague,
  createFantasyTeam,
  fetchFantasyTeam,
  isFantasyApiNotFoundError,
  replaceFantasyRoster,
  updateFantasyLeague,
  updateFantasyTeam,
} from "@/lib/fantasy-team-api";
import type {
  FantasyRosterPlayerCreate,
  FantasyTeamDetailResponse,
} from "@/types/fantasy-team";
import type {
  PaginatedPlayersResponse,
  PlayerSearchResult,
} from "@/types/player";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL;

const SEARCH_DELAY_MS = 300;
const BACKEND_SAVE_DELAY_MS = 550;
const PLAYER_SEARCH_SEASON = 2025;
const CURRENT_TEAM_STORAGE_KEY =
  "fantasy-iq-current-team-id";
const LEGACY_ROSTER_STORAGE_KEY =
  "fantasy-iq-my-team-roster";
const LEGACY_SETTINGS_STORAGE_KEY =
  "fantasy-iq-my-team-settings";

const STARTER_SLOTS = [
  "QB-1",
  "RB-1",
  "RB-2",
  "WR-1",
  "WR-2",
  "TE-1",
  "FLEX-1",
  "DST-1",
  "K-1",
] as const;

const BENCH_SLOTS = [
  "BENCH-1",
  "BENCH-2",
  "BENCH-3",
  "BENCH-4",
  "BENCH-5",
  "BENCH-6",
  "BENCH-7",
] as const;

const ROSTER_SLOTS = [
  ...STARTER_SLOTS,
  ...BENCH_SLOTS,
] as const;

const POSITION_COUNT_LABELS = [
  "QB",
  "RB",
  "WR",
  "TE",
  "DST",
  "K",
] as const;

const POSITION_LIMITS: Record<
  (typeof POSITION_COUNT_LABELS)[number],
  number
> = {
  QB: 2,
  RB: 5,
  WR: 5,
  TE: 2,
  DST: 1,
  K: 1,
};

type RosterSlot = (typeof ROSTER_SLOTS)[number];
type StarterSlot = (typeof STARTER_SLOTS)[number];
type ScoringFormat = "PPR" | "Standard";

type RosterPlayer = {
  gsis_id: string;
  display_name: string;
  position: string | null;
  latest_team: string | null;
  headshot?: string | null;
  bye_week?: number | null;
  roster_slot: RosterSlot;
  is_starter: boolean;
};

type TeamSettings = {
  teamName: string;
  scoringFormat: ScoringFormat;
};

type RosterSearchResult =
  PlayerSearchResult;

type SaveStatus =
  | "loading"
  | "saving"
  | "saved"
  | "error";

const DEFAULT_SETTINGS: TeamSettings = {
  teamName: "My Fantasy Team",
  scoringFormat: "PPR",
};

const DEFAULT_MANUAL_LEAGUE = {
  name: "Fantasy IQ Manual League",
  season: 2025,
  provider: "manual",
  external_league_id: null,
  scoring_format: "ppr" as const,
  team_count: 1,
  reception_points: 1,
  passing_yards_per_point: 25,
  passing_td_points: 4,
  interception_points: -2,
  rushing_yards_per_point: 10,
  rushing_td_points: 6,
  receiving_yards_per_point: 10,
  receiving_td_points: 6,
  qb_slots: 1,
  rb_slots: 2,
  wr_slots: 2,
  te_slots: 1,
  flex_slots: 1,
  superflex_slots: 0,
  dst_slots: 1,
  bench_slots: 7,
  ir_slots: 0,
  draft_type: "snake" as const,
  draft_rounds: 15,
  draft_status: "unscheduled" as const,
  draft_scheduled_at: null,
  draft_pick_seconds: 90,
  draft_order_type: "draft_position" as const,
  draft_order_locked: false,
  draft_autostart: false,
  draft_room_note: null,
  use_faab: false,
  faab_budget: null,
  waiver_rule: "game_time" as const,
  waiver_priority_rule: "rolling" as const,
  waiver_clear_day: "wednesday",
  waiver_clear_time: "03:00",
  dropped_player_waiver_days: 2,
  allow_zero_faab_bids: true,
  trade_review_hours: 48,
  trade_deadline_week: 12,
  playoff_team_count: null,
  playoff_start_week: null,
  commissioner_note: null,
  status: "active",
};

let backendTeamInitializationPromise: Promise<FantasyTeamDetailResponse> | null =
  null;
let lastLegacyMigrationErrorMessage:
  | string
  | null = null;

export default function MyTeamPage() {
  const initializationStartedRef =
    useRef(false);
  const rosterSaveRequestIdRef = useRef(0);
  const settingsSaveRequestIdRef =
    useRef(0);
  const lastSavedRosterSignatureRef =
    useRef(getRosterSignature([]));
  const lastSavedSettingsSignatureRef =
    useRef(
      getSettingsSignature(DEFAULT_SETTINGS),
    );
  const [roster, setRoster] = useState<
    RosterPlayer[]
  >([]);
  const [settings, setSettings] =
    useState<TeamSettings>(
      DEFAULT_SETTINGS,
    );
  const [isLoaded, setIsLoaded] =
    useState(false);
  const [teamId, setTeamId] = useState<
    number | null
  >(null);
  const [leagueId, setLeagueId] =
    useState<number | null>(null);
  const [saveStatus, setSaveStatus] =
    useState<SaveStatus>("loading");
  const [rosterError, setRosterError] =
    useState("");
  const [syncError, setSyncError] =
    useState("");
  const [selectedWeek, setSelectedWeek] =
    useState(1);

  useEffect(() => {
    if (initializationStartedRef.current) {
      return;
    }

    initializationStartedRef.current = true;
    let isCancelled = false;

    const timer = window.setTimeout(() => {
      void initializeBackendTeam()
        .then((detail) => {
          if (isCancelled) {
            return;
          }

          hydrateFromTeamDetail({
            detail,
            setTeamId,
            setLeagueId,
            setRoster,
            setSettings,
            lastSavedRosterSignatureRef,
            lastSavedSettingsSignatureRef,
          });
        })
        .then(() => {
          if (isCancelled) {
            return;
          }

          setSaveStatus("saved");
          setSyncError(
            lastLegacyMigrationErrorMessage ??
              "",
          );
          lastLegacyMigrationErrorMessage = null;
        })
        .catch((error: unknown) => {
          if (isCancelled) {
            return;
          }

          if (
            error instanceof DOMException &&
            error.name === "AbortError"
          ) {
            return;
          }

          console.error(error);
          setSaveStatus("error");
          setSyncError(
            getReadableErrorMessage(error),
          );
        })
        .finally(() => {
          if (!isCancelled) {
            setIsLoaded(true);
          }
        });
    }, 0);

    return () => {
      isCancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    if (!isLoaded || teamId === null) {
      return;
    }

    const rosterSignature =
      getRosterSignature(roster);

    if (
      rosterSignature ===
      lastSavedRosterSignatureRef.current
    ) {
      return;
    }

    const requestId =
      rosterSaveRequestIdRef.current + 1;
    rosterSaveRequestIdRef.current = requestId;

    const timer = window.setTimeout(
      async () => {
        setSaveStatus("saving");
        setSyncError("");

        try {
          await replaceFantasyRoster(
            teamId,
            buildRosterSavePayload(roster),
          );
          const detail = await fetchFantasyTeam(
            teamId,
          );
          const nextRoster =
            mapBackendRoster(detail);

          if (
            requestId ===
            rosterSaveRequestIdRef.current
          ) {
            lastSavedRosterSignatureRef.current =
              getRosterSignature(nextRoster);
            setRoster(nextRoster);
            setSaveStatus("saved");
          }
        } catch (error) {
          if (
            requestId !==
            rosterSaveRequestIdRef.current
          ) {
            return;
          }

          console.error(error);
          setSaveStatus("error");
          setSyncError(
            getReadableErrorMessage(error),
          );
        }
      },
      BACKEND_SAVE_DELAY_MS,
    );

    return () => {
      window.clearTimeout(timer);
    };
  }, [isLoaded, roster, teamId]);

  useEffect(() => {
    if (
      !isLoaded ||
      teamId === null ||
      leagueId === null
    ) {
      return;
    }

    const settingsSignature =
      getSettingsSignature(settings);

    if (
      settingsSignature ===
      lastSavedSettingsSignatureRef.current
    ) {
      return;
    }

    const requestId =
      settingsSaveRequestIdRef.current + 1;
    settingsSaveRequestIdRef.current =
      requestId;

    const timer = window.setTimeout(
      async () => {
        if (!settings.teamName.trim()) {
          setSaveStatus("error");
          setSyncError(
            "Team name cannot be blank.",
          );
          return;
        }

        setSaveStatus("saving");
        setSyncError("");

        try {
          await Promise.all([
            updateFantasyTeam(teamId, {
              name: settings.teamName.trim(),
            }),
            updateFantasyLeague(leagueId, {
              scoring_format:
                toApiScoringFormat(
                  settings.scoringFormat,
                ),
            }),
          ]);

          if (
            requestId ===
            settingsSaveRequestIdRef.current
          ) {
            lastSavedSettingsSignatureRef.current =
              settingsSignature;
            setSaveStatus("saved");
          }
        } catch (error) {
          if (
            requestId !==
            settingsSaveRequestIdRef.current
          ) {
            return;
          }

          console.error(error);
          setSaveStatus("error");
          setSyncError(
            getReadableErrorMessage(error),
          );
        }
      },
      BACKEND_SAVE_DELAY_MS,
    );

    return () => {
      window.clearTimeout(timer);
    };
  }, [isLoaded, leagueId, settings, teamId]);

  const snapshot = useMemo(
    () => buildTeamSnapshot(roster),
    [roster],
  );
  const byeWarning = useMemo(
    () =>
      buildStarterByeWarning(
        roster,
        selectedWeek,
      ),
    [roster, selectedWeek],
  );

  const rosteredPlayerIds = useMemo(
    () =>
      new Set(
        roster.map((player) => player.gsis_id),
      ),
    [roster],
  );

  const isRosterFull =
    roster.length >= ROSTER_SLOTS.length;

  function updateTeamName(teamName: string) {
    setSettings((currentSettings) => ({
      ...currentSettings,
      teamName,
    }));
  }

  function updateScoringFormat(
    scoringFormat: ScoringFormat,
  ) {
    setSettings((currentSettings) => ({
      ...currentSettings,
      scoringFormat,
    }));
  }

  function addPlayer(
    player: RosterSearchResult,
  ) {
    if (rosteredPlayerIds.has(player.gsis_id)) {
      setRosterError(
        `${player.display_name} is already on your roster.`,
      );
      return;
    }

    const positionLimitError =
      getPositionLimitError(player, roster);

    if (positionLimitError) {
      setRosterError(positionLimitError);
      return;
    }

    const openSlot = getBestOpenSlot(
      player,
      roster,
    );

    if (!openSlot) {
      setRosterError(
        "Your roster is full. Remove a player before adding another one.",
      );
      return;
    }

    setRoster((currentRoster) => [
      ...currentRoster,
      {
        gsis_id: player.gsis_id,
        display_name: player.display_name,
        position: player.position,
        latest_team: player.latest_team,
        headshot: player.headshot,
        bye_week: player.bye_week ?? null,
        roster_slot: openSlot,
        is_starter: isStarterSlot(openSlot),
      },
    ]);
    setRosterError("");
  }

  function movePlayer(
    playerId: string,
    destinationSlot: RosterSlot,
  ) {
    const movingPlayer = roster.find(
      (player) => player.gsis_id === playerId,
    );

    if (!movingPlayer) {
      setRosterError(
        "That player is no longer on your roster.",
      );
      return;
    }

    if (
      !isPlayerEligibleForSlot(
        movingPlayer,
        destinationSlot,
      )
    ) {
      setRosterError(
        `${movingPlayer.display_name} is not eligible for ${getSlotDisplayLabel(
          destinationSlot,
        )}.`,
      );
      return;
    }

    const occupyingPlayer = roster.find(
      (player) =>
        player.roster_slot ===
          destinationSlot &&
        player.gsis_id !== playerId,
    );

    if (
      occupyingPlayer &&
      !isPlayerEligibleForSlot(
        occupyingPlayer,
        movingPlayer.roster_slot,
      )
    ) {
      setRosterError(
        `${occupyingPlayer.display_name} cannot move to ${getSlotDisplayLabel(
          movingPlayer.roster_slot,
        )}.`,
      );
      return;
    }

    setRoster((currentRoster) =>
      currentRoster.map((player) => {
        if (player.gsis_id === playerId) {
          return {
            ...player,
            roster_slot: destinationSlot,
            is_starter:
              isStarterSlot(destinationSlot),
          };
        }

        if (
          occupyingPlayer &&
          player.gsis_id ===
            occupyingPlayer.gsis_id
        ) {
          return {
            ...player,
            roster_slot:
              movingPlayer.roster_slot,
            is_starter: isStarterSlot(
              movingPlayer.roster_slot,
            ),
          };
        }

        return player;
      }),
    );
    setRosterError("");
  }

  function removePlayer(playerId: string) {
    setRoster((currentRoster) =>
      currentRoster.filter(
        (player) => player.gsis_id !== playerId,
      ),
    );
    setRosterError("");
  }

  function clearRoster() {
    if (roster.length === 0) {
      return;
    }

    const confirmed = window.confirm(
      "Clear every player from your roster?",
    );

    if (!confirmed) {
      return;
    }

    setRoster([]);
    setRosterError("");
  }

  return (
    <section className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="Roster"
        title="My Team"
        description="Manually build a fantasy roster, organize starters and bench spots, and keep it saved to Fantasy IQ."
      />

      <div className="mt-6 grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
        <TeamSnapshot
          settings={settings}
          snapshot={snapshot}
          selectedWeek={selectedWeek}
          isLoaded={isLoaded}
          saveStatus={saveStatus}
          onTeamNameChange={updateTeamName}
          onScoringFormatChange={
            updateScoringFormat
          }
          onSelectedWeekChange={setSelectedWeek}
        />

        <PlayerSearchCard
          rosteredPlayerIds={rosteredPlayerIds}
          isRosterFull={isRosterFull}
          isReady={isLoaded && teamId !== null}
          onAddPlayer={addPlayer}
        />
      </div>

      {syncError && (
        <div className="mt-5 flex items-start gap-3 border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <p>{syncError}</p>
        </div>
      )}

      {rosterError && (
        <div className="mt-5 flex items-start gap-3 border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <p>{rosterError}</p>
        </div>
      )}

      {byeWarning && (
        <div className="mt-5 flex items-start gap-3 border border-amber-200 bg-amber-50 px-5 py-4 font-semibold text-amber-800">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <p>{byeWarning}</p>
        </div>
      )}

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
        <SaveStatusMessage
          status={saveStatus}
        />

        <button
          type="button"
          onClick={clearRoster}
          disabled={
            roster.length === 0 || !isLoaded
          }
          className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RotateCcw
            size={17}
            aria-hidden="true"
          />
          Clear Roster
        </button>
      </div>

      <LineupSection
        title="Starting Lineup"
        slots={STARTER_SLOTS}
        roster={roster}
        selectedWeek={selectedWeek}
        onMovePlayer={movePlayer}
        onRemovePlayer={removePlayer}
      />

      <LineupSection
        title="Bench"
        slots={BENCH_SLOTS}
        roster={roster}
        selectedWeek={selectedWeek}
        onMovePlayer={movePlayer}
        onRemovePlayer={removePlayer}
      />
    </section>
  );
}

function TeamSnapshot({
  settings,
  snapshot,
  selectedWeek,
  isLoaded,
  saveStatus,
  onTeamNameChange,
  onScoringFormatChange,
  onSelectedWeekChange,
}: {
  settings: TeamSettings;
  snapshot: TeamSnapshotSummary;
  selectedWeek: number;
  isLoaded: boolean;
  saveStatus: SaveStatus;
  onTeamNameChange: (teamName: string) => void;
  onScoringFormatChange: (
    scoringFormat: ScoringFormat,
  ) => void;
  onSelectedWeekChange: (week: number) => void;
}) {
  return (
    <div className="rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-red-700 p-2 text-white">
          <Users size={20} aria-hidden="true" />
        </div>
        <div>
          <h2 className="text-lg font-black text-white">
            Team Snapshot
          </h2>
          <p className="text-xs font-bold uppercase tracking-wide text-neutral-400">
            {getSnapshotStatusLabel(
              isLoaded,
              saveStatus,
            )}
          </p>
        </div>

        <div>
          <label className="mb-2 block text-sm font-black text-neutral-200">
            Week
          </label>
          <select
            value={selectedWeek}
            disabled={!isLoaded}
            onChange={(event) =>
              onSelectedWeekChange(
                Number(event.target.value),
              )
            }
            className="field-control border-white/10 bg-white/95 px-4 py-3 font-semibold text-neutral-950"
          >
            {Array.from(
              { length: 18 },
              (_, index) => index + 1,
            ).map((week) => (
              <option
                key={week}
                value={week}
              >
                Week {week}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="mt-5 grid gap-4 md:grid-cols-3">
        <div>
          <label className="mb-2 block text-sm font-black text-neutral-200">
            Team name
          </label>
          <input
            value={settings.teamName}
            disabled={!isLoaded}
            onChange={(event) =>
              onTeamNameChange(
                event.target.value,
              )
            }
            className="field-control border-white/10 bg-white/95 px-4 py-3 font-semibold text-neutral-950"
          />
        </div>

        <div>
          <label className="mb-2 block text-sm font-black text-neutral-200">
            Scoring format
          </label>
          <select
            value={settings.scoringFormat}
            disabled={!isLoaded}
            onChange={(event) =>
              onScoringFormatChange(
                event.target
                  .value as ScoringFormat,
              )
            }
            className="field-control border-white/10 bg-white/95 px-4 py-3 font-semibold text-neutral-950"
          >
            <option value="PPR">PPR</option>
            <option value="Standard">
              Standard
            </option>
          </select>
        </div>
      </div>

      <div className="mt-5">
        <div className="flex items-center justify-between gap-3 text-xs font-black uppercase tracking-wide">
          <span className="text-neutral-300">
            Roster completion
          </span>
          <span className="text-white">
            {snapshot.completionPercentage.toFixed(
              0,
            )}
            %
          </span>
        </div>
        <div
          className="mt-2 h-2.5 overflow-hidden rounded-full bg-white/15"
          role="progressbar"
          aria-label={`Starting lineup is ${snapshot.completionPercentage.toFixed(
            0,
          )} percent complete.`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={
            snapshot.completionPercentage
          }
        >
          <div
            className="h-full rounded-full bg-red-700"
            style={{
              width: `${snapshot.completionPercentage}%`,
            }}
          />
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <SnapshotMetric
          label="Rostered"
          value={snapshot.totalRostered}
        />
        <SnapshotMetric
          label="Starters"
          value={snapshot.starterCount}
        />
        <SnapshotMetric
          label="Bench"
          value={snapshot.benchCount}
        />
        <SnapshotMetric
          label="Open Slots"
          value={snapshot.openStarterSlots}
        />
      </div>

      <div className="mt-5 grid grid-cols-5 gap-2">
        {POSITION_COUNT_LABELS.map(
          (position) => (
            <div
              key={position}
              className="rounded-lg bg-white/10 px-2 py-2 text-center"
            >
              <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-400">
                {position}
              </p>
              <p className="mt-1 font-black text-white">
                {
                  snapshot.positionCounts[
                    position
                  ]
                }
                <span className="text-neutral-400">
                  /{POSITION_LIMITS[position]}
                </span>
              </p>
            </div>
          ),
        )}
      </div>
    </div>
  );
}

function SnapshotMetric({
  label,
  value,
}: {
  label: string;
  value: number;
}) {
  return (
    <div className="rounded-lg bg-white/10 px-3 py-3">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-400">
        {label}
      </p>
      <p className="mt-1 text-2xl font-black text-white">
        {value}
      </p>
    </div>
  );
}

function SaveStatusMessage({
  status,
}: {
  status: SaveStatus;
}) {
  if (
    status === "loading" ||
    status === "saving"
  ) {
    return (
      <div className="inline-flex items-center gap-2 text-sm font-bold text-neutral-500">
        <LoaderCircle
          size={18}
          className="animate-spin text-red-700"
          aria-hidden="true"
        />
        {status === "loading"
          ? "Loading roster"
          : "Saving roster"}
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="inline-flex items-center gap-2 text-sm font-bold text-red-700">
        <AlertCircle
          size={18}
          aria-hidden="true"
        />
        Save failed
      </div>
    );
  }

  return (
    <div className="inline-flex items-center gap-2 text-sm font-bold text-neutral-500">
      <CheckCircle2
        size={18}
        className="text-emerald-700"
        aria-hidden="true"
      />
      Saved to Fantasy IQ
    </div>
  );
}

function getSnapshotStatusLabel(
  isLoaded: boolean,
  saveStatus: SaveStatus,
) {
  if (!isLoaded) {
    return "Loading";
  }

  if (saveStatus === "saving") {
    return "Saving";
  }

  if (saveStatus === "error") {
    return "Sync issue";
  }

  return "Database roster";
}

function PlayerSearchCard({
  rosteredPlayerIds,
  isRosterFull,
  isReady,
  onAddPlayer,
}: {
  rosteredPlayerIds: Set<string>;
  isRosterFull: boolean;
  isReady: boolean;
  onAddPlayer: (
    player: RosterSearchResult,
  ) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<
    RosterSearchResult[]
  >([]);
  const [isSearching, setIsSearching] =
    useState(false);
  const [searchError, setSearchError] =
    useState("");
  const [hasSearched, setHasSearched] =
    useState(false);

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
          setHasSearched(true);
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
              include_team_defenses: "true",
              season:
                PLAYER_SEARCH_SEASON.toString(),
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
          setHasSearched(true);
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
          setHasSearched(true);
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
      setHasSearched(false);
      setIsSearching(false);
    }
  }

  return (
    <div className="surface p-5">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-neutral-900 p-2 text-white">
          <Search
            size={20}
            aria-hidden="true"
          />
        </div>
        <div>
          <h2 className="text-lg font-black text-neutral-950">
            Player and Defense Search
          </h2>
          <p className="text-xs font-bold uppercase tracking-wide text-neutral-500">
            Add players or team defenses manually
          </p>
        </div>
      </div>

      <div className="relative mt-5">
        <Search
          size={18}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-neutral-500"
          aria-hidden="true"
        />
        <input
          value={query}
          onChange={(event) =>
            updateQuery(event.target.value)
          }
          disabled={!isReady}
          placeholder="Search players or team defenses..."
          className="field-control px-4 py-3 pl-10 pr-10"
        />
        {isSearching && (
          <LoaderCircle
            size={17}
            className="absolute right-3 top-1/2 -translate-y-1/2 animate-spin text-red-700"
            aria-hidden="true"
          />
        )}
      </div>

      {!isReady && (
        <div className="mt-3 rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 text-sm font-semibold text-neutral-600">
          Your fantasy team is loading before
          players can be added.
        </div>
      )}

      {isReady && isRosterFull && (
        <div className="mt-3 rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 text-sm font-semibold text-neutral-600">
          Your roster is full. Remove a player
          before adding another one.
        </div>
      )}

      {searchError && (
        <p className="mt-3 text-sm font-semibold text-red-700">
          {searchError}
        </p>
      )}

      {query.trim().length < 2 && (
        <div className="mt-5 rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-6 text-center text-sm font-semibold text-neutral-500">
          Type at least two characters to search
          players and team defenses.
        </div>
      )}

      {query.trim().length >= 2 &&
        hasSearched &&
        results.length === 0 &&
        !searchError && (
          <div className="mt-5 rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-6 text-center text-sm font-semibold text-neutral-500">
            No players found for this search.
          </div>
        )}

      {results.length > 0 && (
        <div className="mt-5 divide-y divide-neutral-100 overflow-hidden rounded-lg border border-neutral-200">
          {results.map((player) => {
            const isRostered =
              rosteredPlayerIds.has(
                player.gsis_id,
              );
            const addBlockReason =
              getSearchResultAddBlockReason(
                player,
              );
            const isBlocked =
              Boolean(addBlockReason);

            return (
              <div
                key={player.gsis_id}
                className="flex items-center gap-3 bg-white px-4 py-3"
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

                <button
                  type="button"
                  onClick={() =>
                    onAddPlayer(player)
                  }
                  disabled={
                    isRostered ||
                    isRosterFull ||
                    isBlocked ||
                    !isReady
                  }
                  title={addBlockReason}
                  className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-red-700 px-3 py-2 text-xs font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-300 disabled:text-neutral-600"
                >
                  <Plus
                    size={16}
                    aria-hidden="true"
                  />
                  {isRostered
                    ? "Rostered"
                    : isBlocked
                      ? "Not eligible"
                      : "Add"}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function LineupSection({
  title,
  slots,
  roster,
  selectedWeek,
  onMovePlayer,
  onRemovePlayer,
}: {
  title: string;
  slots: readonly RosterSlot[];
  roster: RosterPlayer[];
  selectedWeek: number;
  onMovePlayer: (
    playerId: string,
    destinationSlot: RosterSlot,
  ) => void;
  onRemovePlayer: (playerId: string) => void;
}) {
  return (
    <section className="surface mt-6 overflow-hidden">
      <div className="flex items-center gap-3 border-b border-neutral-100 px-5 py-5">
        <div className="rounded-lg bg-neutral-900 p-2 text-white">
          <ShieldCheck
            size={20}
            aria-hidden="true"
          />
        </div>
        <h2 className="text-lg font-black text-neutral-950">
          {title}
        </h2>
      </div>

      <div className="grid gap-3 p-5 sm:grid-cols-2 xl:grid-cols-4">
        {slots.map((slot) => {
          const assignedPlayer =
            roster.find(
              (player) =>
                player.roster_slot === slot,
            ) ?? null;

          return (
            <RosterSlotCard
              key={slot}
              slot={slot}
              player={assignedPlayer}
              roster={roster}
              selectedWeek={selectedWeek}
              onMovePlayer={onMovePlayer}
              onRemovePlayer={onRemovePlayer}
            />
          );
        })}
      </div>
    </section>
  );
}

function RosterSlotCard({
  slot,
  player,
  roster,
  selectedWeek,
  onMovePlayer,
  onRemovePlayer,
}: {
  slot: RosterSlot;
  player: RosterPlayer | null;
  roster: RosterPlayer[];
  selectedWeek: number;
  onMovePlayer: (
    playerId: string,
    destinationSlot: RosterSlot,
  ) => void;
  onRemovePlayer: (playerId: string) => void;
}) {
  if (!player) {
    return (
      <div
        className={[
          "rounded-lg border border-dashed p-4",
          isStarterSlot(slot)
            ? "border-red-200 bg-red-50/60"
            : "border-neutral-300 bg-neutral-50",
        ].join(" ")}
      >
        <p className="text-xs font-black uppercase tracking-wide text-red-700">
          {getSlotDisplayLabel(slot)}
        </p>
        <p className="mt-3 text-sm font-black text-neutral-950">
          Unassigned
        </p>
        <p className="mt-2 text-xs font-semibold leading-5 text-neutral-500">
          Search for an eligible player to fill
          this slot.
        </p>
      </div>
    );
  }

  const eligibleSlots =
    getEligibleDestinationSlots(player);
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-black uppercase tracking-wide text-red-700">
            {getSlotDisplayLabel(slot)}
          </p>
          <p className="mt-1 text-[0.68rem] font-bold uppercase tracking-wide text-neutral-500">
            {player.is_starter
              ? "Starter"
              : "Bench"}
          </p>
        </div>

        <button
          type="button"
          onClick={() =>
            onRemovePlayer(player.gsis_id)
          }
          aria-label={`Remove ${player.display_name}`}
          className="rounded-lg p-2 text-neutral-400 transition hover:bg-red-50 hover:text-red-700"
        >
          <Trash2 size={17} />
        </button>
      </div>

      <div className="mt-4 flex items-center gap-3">
        <PlayerAvatar
          name={player.display_name}
          headshot={player.headshot ?? null}
          size="sm"
        />
        <div className="min-w-0">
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
              selectedWeek={selectedWeek}
              showUnavailable
            />
          </div>
        </div>
      </div>

      <label className="mt-4 block text-xs font-black uppercase tracking-wide text-neutral-500">
        Move slot
      </label>
      <select
        value={player.roster_slot}
        onChange={(event) =>
          onMovePlayer(
            player.gsis_id,
            event.target.value as RosterSlot,
          )
        }
        className="field-control mt-2 px-3 py-2 text-sm font-semibold"
      >
        {eligibleSlots.map((destinationSlot) => {
          const occupant = roster.find(
            (rosterPlayer) =>
              rosterPlayer.roster_slot ===
                destinationSlot &&
              rosterPlayer.gsis_id !==
                player.gsis_id,
          );

          return (
            <option
              key={destinationSlot}
              value={destinationSlot}
            >
              {getSlotOptionLabel(
                destinationSlot,
                occupant,
              )}
            </option>
          );
        })}
      </select>
    </div>
  );
}

type TeamSnapshotSummary = {
  totalRostered: number;
  starterCount: number;
  benchCount: number;
  openStarterSlots: number;
  completionPercentage: number;
  positionCounts: Record<
    (typeof POSITION_COUNT_LABELS)[number],
    number
  >;
};

function buildTeamSnapshot(
  roster: RosterPlayer[],
): TeamSnapshotSummary {
  const starterCount = roster.filter(
    (player) => player.is_starter,
  ).length;

  const positionCounts = {
    QB: 0,
    RB: 0,
    WR: 0,
    TE: 0,
    DST: 0,
    K: 0,
  };

  for (const player of roster) {
    const position =
      normalizePosition(player.position);

    if (position in positionCounts) {
      positionCounts[
        position as keyof typeof positionCounts
      ] += 1;
    }
  }

  return {
    totalRostered: roster.length,
    starterCount,
    benchCount: roster.length - starterCount,
    openStarterSlots:
      STARTER_SLOTS.length - starterCount,
    completionPercentage: Math.round(
      (starterCount / STARTER_SLOTS.length) *
        100,
    ),
    positionCounts,
  };
}

function buildStarterByeWarning(
  roster: RosterPlayer[],
  selectedWeek: number,
) {
  const startersOnBye = roster.filter(
    (player) =>
      player.is_starter &&
      player.bye_week === selectedWeek,
  );

  if (startersOnBye.length === 0) {
    return "";
  }

  if (startersOnBye.length === 1) {
    return `${startersOnBye[0].display_name} is on bye in Week ${selectedWeek}.`;
  }

  return `${startersOnBye.length} starters share Week ${selectedWeek} bye.`;
}

function getSearchResultAddBlockReason(
  player: RosterSearchResult,
) {
  const normalizedPosition =
    normalizePosition(player.position);

  if (!isCountedPosition(normalizedPosition)) {
    return `${player.position ?? "This position"} is not supported by this fantasy roster.`;
  }

  if (
    normalizedPosition === "DST" &&
    !isTeamDefenseResult(player)
  ) {
    return "Add the team defense result instead of an individual defensive player.";
  }

  return "";
}

function getPositionLimitError(
  player: Pick<
    RosterPlayer,
    "display_name" | "gsis_id" | "position"
  >,
  roster: Array<Pick<RosterPlayer, "position">>,
) {
  const normalizedPosition =
    normalizePosition(player.position);

  if (!isCountedPosition(normalizedPosition)) {
    return `${player.display_name} cannot be added because ${player.position ?? "that position"} is not supported by this fantasy roster.`;
  }

  if (
    normalizedPosition === "DST" &&
    !isTeamDefenseResult(player)
  ) {
    return `${player.display_name} cannot be added as an individual defensive player. Search for the team defense instead.`;
  }

  const currentPositionCount =
    roster.filter(
      (rosterPlayer) =>
        normalizePosition(
          rosterPlayer.position,
        ) === normalizedPosition,
    ).length;

  const positionLimit =
    POSITION_LIMITS[normalizedPosition];

  if (
    currentPositionCount >= positionLimit
  ) {
    return `You already have the maximum ${positionLimit} ${normalizedPosition} player${
      positionLimit === 1 ? "" : "s"
    } allowed on this roster. Remove one before adding another.`;
  }

  return "";
}

function isTeamDefenseResult(
  player: Pick<RosterPlayer, "gsis_id">,
) {
  return player.gsis_id.startsWith(
    "TEAM-DEF-",
  );
}

function getBestOpenSlot(
  player: RosterSearchResult,
  roster: RosterPlayer[],
): RosterSlot | null {
  const occupiedSlots = new Set(
    roster.map(
      (rosterPlayer) =>
        rosterPlayer.roster_slot,
    ),
  );

  const preferredSlots =
    getPreferredStarterSlots(player.position);

  const openStarterSlot =
    preferredSlots.find(
      (slot) => !occupiedSlots.has(slot),
    );

  if (openStarterSlot) {
    return openStarterSlot;
  }

  return (
    BENCH_SLOTS.find(
      (slot) => !occupiedSlots.has(slot),
    ) ?? null
  );
}

function getPreferredStarterSlots(
  position: string | null,
): RosterSlot[] {
  const normalizedPosition =
    normalizePosition(position);

  if (normalizedPosition === "QB") {
    return ["QB-1"];
  }

  if (normalizedPosition === "RB") {
    return ["RB-1", "RB-2", "FLEX-1"];
  }

  if (normalizedPosition === "WR") {
    return ["WR-1", "WR-2", "FLEX-1"];
  }

  if (normalizedPosition === "TE") {
    return ["TE-1", "FLEX-1"];
  }

  if (normalizedPosition === "DST") {
    return ["DST-1"];
  }

  if (normalizedPosition === "K") {
    return ["K-1"];
  }

  return [];
}

function getEligibleDestinationSlots(
  player: RosterPlayer,
): RosterSlot[] {
  return ROSTER_SLOTS.filter((slot) =>
    isPlayerEligibleForSlot(player, slot),
  );
}

function isPlayerEligibleForSlot(
  player: Pick<
    RosterPlayer,
    "gsis_id" | "position"
  >,
  slot: RosterSlot,
) {
  const normalizedPosition =
    normalizePosition(player.position);

  if (
    normalizedPosition === "DST" &&
    !isTeamDefenseResult(player)
  ) {
    return false;
  }

  if (isBenchSlot(slot)) {
    return true;
  }

  const slotLabel = getSlotDisplayLabel(slot);

  if (slotLabel === "FLEX") {
    return [
      "RB",
      "WR",
      "TE",
    ].includes(normalizedPosition);
  }

  if (slotLabel === "DST") {
    return normalizedPosition === "DST";
  }

  if (slotLabel === "K") {
    return normalizedPosition === "K";
  }

  return normalizedPosition === slotLabel;
}

function normalizePosition(
  position: string | null,
) {
  const normalizedPosition = (
    position ?? ""
  ).toUpperCase();

  if (
    normalizedPosition === "DEF" ||
    normalizedPosition === "DST"
  ) {
    return "DST";
  }

  if (normalizedPosition === "K") {
    return "K";
  }

  return normalizedPosition;
}

function isCountedPosition(
  position: string,
): position is (typeof POSITION_COUNT_LABELS)[number] {
  return POSITION_COUNT_LABELS.includes(
    position as (typeof POSITION_COUNT_LABELS)[number],
  );
}

function getSlotDisplayLabel(slot: RosterSlot) {
  return slot.split("-")[0];
}

function getSlotOptionLabel(
  slot: RosterSlot,
  occupant: RosterPlayer | undefined,
) {
  const baseLabel = `${getSlotDisplayLabel(
    slot,
  )} ${slot.split("-")[1]}`;

  return occupant
    ? `${baseLabel} - swap with ${occupant.display_name}`
    : baseLabel;
}

function isStarterSlot(
  slot: RosterSlot,
): slot is StarterSlot {
  return STARTER_SLOTS.includes(
    slot as StarterSlot,
  );
}

function isBenchSlot(slot: RosterSlot) {
  return slot.startsWith("BENCH");
}

function initializeBackendTeam() {
  if (backendTeamInitializationPromise) {
    return backendTeamInitializationPromise;
  }

  backendTeamInitializationPromise =
    initializeBackendTeamInternal().finally(
      () => {
        backendTeamInitializationPromise = null;
      },
    );

  return backendTeamInitializationPromise;
}

async function initializeBackendTeamInternal() {
  const savedTeamId = readCurrentTeamId();

  if (savedTeamId !== null) {
    try {
      const detail = await fetchFantasyTeam(
        savedTeamId,
      );
      return migrateLegacyRosterIfNeeded(
        detail,
      );
    } catch (error) {
      if (
        error instanceof DOMException ||
        !isFantasyApiNotFoundError(error)
      ) {
        throw error;
      }

      clearCurrentTeamId();
    }
  }

  const league = await createFantasyLeague(
    DEFAULT_MANUAL_LEAGUE,
  );
  const team = await createFantasyTeam(
    {
      league_id: league.id,
      name: DEFAULT_SETTINGS.teamName,
      owner_name: null,
      external_team_id: null,
      is_user_team: true,
    },
  );

  saveCurrentTeamId(team.id);

  const detail = await fetchFantasyTeam(
    team.id,
  );

  return migrateLegacyRosterIfNeeded(
    detail,
  );
}

async function migrateLegacyRosterIfNeeded(
  detail: FantasyTeamDetailResponse,
) {
  const legacyRoster = readLegacyRoster();
  const legacySettings = readLegacySettings();
  const canMigrateRoster =
    detail.roster.length === 0 &&
    legacyRoster.length > 0;
  const shouldMigrateSettings =
    detail.roster.length === 0 &&
    hasLegacySettings();

  if (
    !canMigrateRoster &&
    !shouldMigrateSettings
  ) {
    lastLegacyMigrationErrorMessage = null;
    return detail;
  }

  try {
    if (shouldMigrateSettings) {
      await Promise.all([
        updateFantasyTeam(
          detail.team.id,
          {
            name: legacySettings.teamName.trim(),
          },
        ),
        updateFantasyLeague(
          detail.league.id,
          {
            scoring_format:
              toApiScoringFormat(
                legacySettings.scoringFormat,
              ),
          },
        ),
      ]);
    }

    if (canMigrateRoster) {
      await replaceFantasyRoster(
        detail.team.id,
        buildRosterSavePayload(legacyRoster),
      );
    }

    clearLegacyStorage();
    lastLegacyMigrationErrorMessage = null;

    return fetchFantasyTeam(
      detail.team.id,
    );
  } catch (error) {
    console.error(error);
    lastLegacyMigrationErrorMessage = `Saved browser roster could not be migrated: ${getReadableErrorMessage(
      error,
    )}`;
    return detail;
  }
}

function hydrateFromTeamDetail({
  detail,
  setTeamId,
  setLeagueId,
  setRoster,
  setSettings,
  lastSavedRosterSignatureRef,
  lastSavedSettingsSignatureRef,
}: {
  detail: FantasyTeamDetailResponse;
  setTeamId: (teamId: number) => void;
  setLeagueId: (leagueId: number) => void;
  setRoster: (
    roster: RosterPlayer[],
  ) => void;
  setSettings: (
    settings: TeamSettings,
  ) => void;
  lastSavedRosterSignatureRef: {
    current: string;
  };
  lastSavedSettingsSignatureRef: {
    current: string;
  };
}) {
  const nextRoster =
    mapBackendRoster(detail);
  const nextSettings =
    mapBackendSettings(detail);

  lastSavedRosterSignatureRef.current =
    getRosterSignature(nextRoster);
  lastSavedSettingsSignatureRef.current =
    getSettingsSignature(nextSettings);

  setTeamId(detail.team.id);
  setLeagueId(detail.league.id);
  setRoster(nextRoster);
  setSettings(nextSettings);
}

function readCurrentTeamId() {
  if (typeof window === "undefined") {
    return null;
  }

  const savedTeamId =
    window.localStorage.getItem(
      CURRENT_TEAM_STORAGE_KEY,
    );
  const parsedTeamId = Number(savedTeamId);

  return Number.isInteger(parsedTeamId) &&
    parsedTeamId > 0
    ? parsedTeamId
    : null;
}

function saveCurrentTeamId(teamId: number) {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.setItem(
    CURRENT_TEAM_STORAGE_KEY,
    teamId.toString(),
  );
}

function clearCurrentTeamId() {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.removeItem(
    CURRENT_TEAM_STORAGE_KEY,
  );
}

function readLegacyRoster() {
  if (typeof window === "undefined") {
    return [];
  }

  return parseRoster(
    window.localStorage.getItem(
      LEGACY_ROSTER_STORAGE_KEY,
    ),
  );
}

function readLegacySettings() {
  if (typeof window === "undefined") {
    return DEFAULT_SETTINGS;
  }

  return parseSettings(
    window.localStorage.getItem(
      LEGACY_SETTINGS_STORAGE_KEY,
    ),
  );
}

function hasLegacySettings() {
  if (typeof window === "undefined") {
    return false;
  }

  return (
    window.localStorage.getItem(
      LEGACY_SETTINGS_STORAGE_KEY,
    ) !== null
  );
}

function clearLegacyStorage() {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.removeItem(
    LEGACY_ROSTER_STORAGE_KEY,
  );
  window.localStorage.removeItem(
    LEGACY_SETTINGS_STORAGE_KEY,
  );
}

function mapBackendRoster(
  detail: FantasyTeamDetailResponse,
) {
  return parseRoster(
    JSON.stringify(
      detail.roster.map((player) => ({
        gsis_id: player.player_id,
        display_name:
          player.display_name ??
          player.player_id,
        position: player.position,
        latest_team: player.latest_team,
        headshot: player.headshot,
        bye_week: player.bye_week,
        roster_slot: player.roster_slot,
        is_starter: player.is_starter,
      })),
    ),
  );
}

function mapBackendSettings(
  detail: FantasyTeamDetailResponse,
) {
  return {
    teamName:
      detail.team.name.trim() ||
      DEFAULT_SETTINGS.teamName,
    scoringFormat: fromApiScoringFormat(
      detail.league.scoring_format,
    ),
  };
}

function buildRosterSavePayload(
  roster: RosterPlayer[],
): FantasyRosterPlayerCreate[] {
  return roster.map((player) => ({
    player_id: player.gsis_id,
    roster_slot: player.roster_slot,
    is_starter: isStarterSlot(
      player.roster_slot,
    ),
  }));
}

function getRosterSignature(
  roster: RosterPlayer[],
) {
  return JSON.stringify(
    buildRosterSavePayload(roster),
  );
}

function getSettingsSignature(
  settings: TeamSettings,
) {
  return JSON.stringify({
    teamName: settings.teamName.trim(),
    scoringFormat: settings.scoringFormat,
  });
}

function toApiScoringFormat(
  scoringFormat: ScoringFormat,
) {
  return scoringFormat === "PPR"
    ? "ppr"
    : "standard";
}

function fromApiScoringFormat(
  scoringFormat: string,
): ScoringFormat {
  return scoringFormat.toLowerCase() ===
    "standard"
    ? "Standard"
    : "PPR";
}

function getReadableErrorMessage(
  error: unknown,
) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return "Fantasy team data could not be saved.";
}

function parseRoster(
  serializedRoster: string | null,
): RosterPlayer[] {
  if (!serializedRoster) {
    return [];
  }

  try {
    const parsedRoster: unknown =
      JSON.parse(serializedRoster);

    if (!Array.isArray(parsedRoster)) {
      return [];
    }

    const validatedRoster: RosterPlayer[] = [];
    const usedPlayerIds = new Set<string>();
    const usedSlots = new Set<RosterSlot>();

    for (const item of parsedRoster) {
      if (!isStoredRosterPlayer(item)) {
        continue;
      }

      if (
        !isPlayerEligibleForSlot(
          item,
          item.roster_slot,
        )
      ) {
        continue;
      }

      if (
        getPositionLimitError(
          item,
          validatedRoster,
        )
      ) {
        continue;
      }

      if (
        usedPlayerIds.has(item.gsis_id) ||
        usedSlots.has(item.roster_slot)
      ) {
        continue;
      }

      usedPlayerIds.add(item.gsis_id);
      usedSlots.add(item.roster_slot);
      validatedRoster.push({
        ...item,
        bye_week:
          typeof item.bye_week === "number"
            ? item.bye_week
            : null,
        is_starter: isStarterSlot(
          item.roster_slot,
        ),
      });
    }

    return validatedRoster;
  } catch {
    return [];
  }
}

function parseSettings(
  serializedSettings: string | null,
): TeamSettings {
  if (!serializedSettings) {
    return DEFAULT_SETTINGS;
  }

  try {
    const parsedSettings: unknown =
      JSON.parse(serializedSettings);

    if (
      !parsedSettings ||
      typeof parsedSettings !== "object"
    ) {
      return DEFAULT_SETTINGS;
    }

    const maybeSettings =
      parsedSettings as Partial<TeamSettings>;

    return {
      teamName:
        typeof maybeSettings.teamName ===
          "string" &&
        maybeSettings.teamName.trim()
          ? maybeSettings.teamName
          : DEFAULT_SETTINGS.teamName,
      scoringFormat:
        maybeSettings.scoringFormat ===
          "Standard" ||
        maybeSettings.scoringFormat === "PPR"
          ? maybeSettings.scoringFormat
          : DEFAULT_SETTINGS.scoringFormat,
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

function isStoredRosterPlayer(
  value: unknown,
): value is RosterPlayer {
  if (!value || typeof value !== "object") {
    return false;
  }

  const player =
    value as Partial<RosterPlayer>;

  return (
    typeof player.gsis_id === "string" &&
    typeof player.display_name ===
      "string" &&
    (typeof player.position === "string" ||
      player.position === null) &&
    (typeof player.latest_team === "string" ||
      player.latest_team === null) &&
    (typeof player.headshot === "string" ||
      player.headshot === null ||
      typeof player.headshot === "undefined") &&
    (typeof player.bye_week === "number" ||
      player.bye_week === null ||
      typeof player.bye_week === "undefined") &&
    typeof player.roster_slot === "string" &&
    isRosterSlot(player.roster_slot)
  );
}

function isRosterSlot(
  value: string,
): value is RosterSlot {
  return ROSTER_SLOTS.includes(
    value as RosterSlot,
  );
}
