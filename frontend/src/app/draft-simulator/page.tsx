"use client";

import {
  AlertCircle,
  Check,
  ChevronDown,
  ClipboardPenLine,
  DoorOpen,
  LoaderCircle,
  Play,
  RotateCcw,
  Search,
  Undo2,
  XCircle,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import PlayerAvatar from "@/components/player-avatar";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import { PageHeader } from "@/components/platform-ui";
import {
  getAIAdvisorStatus,
  requestDraftAIAnalysis,
} from "@/lib/ai-advisor-api";
import {
  formatAdpValue,
  formatDraftNumber,
  formatOptionalText,
  formatRank,
  formatSignedDraftNumber,
  getAdpSignal,
  getDraftValueLabel,
  getDraftValueShortLabel,
  getHistoricalComparisonLabel,
  getPrimaryDraftPpg,
  getProjectionDelta,
  getProjectionSourceLabel,
  getProjectionStatusLabel,
} from "@/lib/draft-player-display";
import {
  advanceDraftSimulation,
  cancelDraftSimulation,
  createDraftSimulation,
  draftSimulationPlayer,
  getDraftSimulation,
  getDraftSimulationGrade,
  getDraftSimulationOpponents,
  getDraftSimulationRecommendation,
  getDraftSimulationSummary,
  resetDraftSimulation,
  undoDraftSimulationPick,
} from "@/lib/draft-simulator-api";
import { listFantasyLeagues } from "@/lib/fantasy-team-api";
import type {
  DraftBoardPlayer,
  DraftRecommendationResponse,
} from "@/types/draft-assistant";
import type {
  DraftSimulationGrade,
  DraftSimulationLeagueContext,
  DraftSimulationPick,
  DraftSimulationState,
  DraftSimulationSummary,
  DraftSimulationTeamState,
  OpponentStyles,
} from "@/types/draft-simulator";
import type { FantasyLeague } from "@/types/fantasy-team";
import type {
  AIAdvisorResponse,
  AIDraftAnalysisRequest,
} from "@/types/ai-advisor";

const ACTIVE_SIMULATION_STORAGE_KEY =
  "fantasy-iq-active-draft-simulation-id";
const DRAFT_ANALYSIS_SEASON = 2026;
const AI_OVERRIDE_CONFIDENCE_THRESHOLD = 0.65;

const POSITION_FILTERS = [
  "ALL",
  "QB",
  "RB",
  "WR",
  "TE",
  "DST",
  "K",
] as const;

type PositionFilter =
  (typeof POSITION_FILTERS)[number];

type ActiveTab =
  | "players"
  | "recent"
  | "board";

type DraftSimulationRosterPlayer =
  DraftSimulationTeamState["players"][number];

type SimulatedRosterSlot = {
  label: string;
  isStarter: boolean;
  player: DraftSimulationRosterPlayer | null;
};

type SetupState = {
  selectedLeagueId: number | null;
  draftPosition: number;
  simulationName: string;
};

const DEFAULT_SETUP: SetupState = {
  selectedLeagueId: null,
  draftPosition: 1,
  simulationName: "Mock Draft",
};

export default function DraftSimulatorPage() {
  const [leagues, setLeagues] = useState<
    FantasyLeague[]
  >([]);
  const [setup, setSetup] =
    useState<SetupState>(DEFAULT_SETUP);
  const [simulation, setSimulation] =
    useState<DraftSimulationState | null>(
      null,
    );
  const [
    resumableSimulation,
    setResumableSimulation,
  ] = useState<DraftSimulationState | null>(
    null,
  );
  const [
    recommendation,
    setRecommendation,
  ] = useState<DraftRecommendationResponse | null>(
    null,
  );
  const [summary, setSummary] =
    useState<DraftSimulationSummary | null>(
      null,
    );
  const [grade, setGrade] =
    useState<DraftSimulationGrade | null>(
      null,
    );
  const [opponents, setOpponents] =
    useState<OpponentStyles | null>(null);
  const [selectedPlayer, setSelectedPlayer] =
    useState<DraftBoardPlayer | null>(
      null,
    );
  const [positionFilter, setPositionFilter] =
    useState<PositionFilter>("ALL");
  const [searchQuery, setSearchQuery] =
    useState("");
  const [activeTab, setActiveTab] =
    useState<ActiveTab>("players");
  const [isLoading, setIsLoading] =
    useState(true);
  const [isCreating, setIsCreating] =
    useState(false);
  const [isAdvancing, setIsAdvancing] =
    useState(false);
  const [isDrafting, setIsDrafting] =
    useState(false);
  const [
    isLoadingRecommendation,
    setIsLoadingRecommendation,
  ] = useState(false);
  const [isUndoing, setIsUndoing] =
    useState(false);
  const [isResetting, setIsResetting] =
    useState(false);
  const [isCancelling, setIsCancelling] =
    useState(false);
  const [
    isLoadingCompleted,
    setIsLoadingCompleted,
  ] = useState(false);
  const [errorMessage, setErrorMessage] =
    useState("");
  const [successMessage, setSuccessMessage] =
    useState("");
  const [draftAiAnalysis, setDraftAiAnalysis] =
    useState<AIAdvisorResponse | null>(null);
  const [isDraftAiLoading, setIsDraftAiLoading] =
    useState(false);
  const [draftAiMessage, setDraftAiMessage] =
    useState("");

  const lastAdvanceKey = useRef("");
  const lastRecommendationKey = useRef("");
  const lastAiRecommendationKey = useRef("");
  const lastCompletedKey = useRef("");

  const selectedLeague = useMemo(
    () =>
      leagues.find(
        (league) =>
          league.id === setup.selectedLeagueId,
      ) ?? null,
    [leagues, setup.selectedLeagueId],
  );

  const hydrateStoredSimulation =
    useCallback(
      async (signal?: AbortSignal) => {
        const savedSimulationId =
          readStoredSimulationId();

        if (savedSimulationId === null) {
          return;
        }

        try {
          const savedSimulation =
            await getDraftSimulation(
              savedSimulationId,
              signal,
            );
          if (
            savedSimulation.status ===
            "cancelled"
          ) {
            clearStoredSimulation();
            return;
          }
          setResumableSimulation(
            savedSimulation,
          );
        } catch (error) {
          if (isAbortError(error)) {
            return;
          }
          clearStoredSimulation();
        }
      },
      [],
    );

  const loadCompletedDraft =
    useCallback(
      async (simulationId: number) => {
        setIsLoadingCompleted(true);
        setErrorMessage("");

        try {
          const [
            nextSummary,
            nextGrade,
          ] = await Promise.all([
            getDraftSimulationSummary(
              simulationId,
            ),
            getDraftSimulationGrade(
              simulationId,
            ),
          ]);
          setSummary(nextSummary);
          setGrade(nextGrade);
        } catch (error) {
          console.error(error);
          setErrorMessage(
            getReadableErrorMessage(error),
          );
        } finally {
          setIsLoadingCompleted(false);
        }
      },
      [],
    );

  const fetchRecommendation =
    useCallback(
      async (simulationId: number) => {
        setIsLoadingRecommendation(true);
        setErrorMessage("");

        try {
          const response =
            await getDraftSimulationRecommendation(
              simulationId,
            );
          setRecommendation(
            response.recommendation,
          );
          setSelectedPlayer(
            response.recommendation
              ?.final_recommended_player ??
              response.recommendation
                ?.recommended_player ??
              null,
          );
        } catch (error) {
          console.error(error);
          setErrorMessage(
            getReadableErrorMessage(error),
          );
        } finally {
          setIsLoadingRecommendation(false);
        }
      },
      [],
    );

  const advanceToUserTurn =
    useCallback(
      async (nextSimulation: DraftSimulationState) => {
        const turn =
          nextSimulation.current_turn;

        if (
          nextSimulation.status !== "active" ||
          !turn ||
          turn.is_user_turn ||
          isAdvancing
        ) {
          return;
        }

        const key = `${nextSimulation.id}:${turn.overall_pick}`;
        if (lastAdvanceKey.current === key) {
          return;
        }

        lastAdvanceKey.current = key;
        setIsAdvancing(true);
        setErrorMessage("");

        try {
          const response =
            await advanceDraftSimulation(
              nextSimulation.id,
              500,
            );
          setSimulation(response.simulation);
          setRecommendation(null);
          setSelectedPlayer(null);
          setSuccessMessage(
            response.cpu_picks_made > 0
              ? `${response.cpu_picks_made} CPU picks simulated.`
              : "",
          );
        } catch (error) {
          console.error(error);
          setErrorMessage(
            getReadableErrorMessage(error),
          );
        } finally {
          setIsAdvancing(false);
        }
      },
      [isAdvancing],
    );

  useEffect(() => {
    if (!simulation) {
      return;
    }

    if (simulation.status === "cancelled") {
      clearStoredSimulation();
      return;
    }

    writeStoredSimulationId(simulation.id);

    if (
      simulation.status === "active" &&
      simulation.current_turn &&
      !simulation.current_turn.is_user_turn
    ) {
      const timer = window.setTimeout(() => {
        void advanceToUserTurn(simulation);
      }, 0);

      return () =>
        window.clearTimeout(timer);
    }
  }, [advanceToUserTurn, simulation]);

  useEffect(() => {
    if (
      !simulation ||
      simulation.status !== "active" ||
      !simulation.current_turn?.is_user_turn
    ) {
      return;
    }

    const key = `${simulation.id}:${simulation.current_turn.overall_pick}`;
    if (lastRecommendationKey.current === key) {
      return;
    }

    lastRecommendationKey.current = key;
    void fetchRecommendation(simulation.id);
  }, [fetchRecommendation, simulation]);

  useEffect(() => {
    if (
      !simulation ||
      simulation.status !== "active" ||
      !simulation.current_turn?.is_user_turn ||
      !recommendation
    ) {
      return;
    }

    const key = `${simulation.id}:${simulation.current_turn.overall_pick}:${recommendation.recommended_player.player_id}`;
    if (lastAiRecommendationKey.current === key) {
      return;
    }

    const aiPayload =
      buildSimulationDraftAIRequest(
        simulation,
        recommendation,
      );

    if (!aiPayload) {
      return;
    }

    const controller = new AbortController();
    lastAiRecommendationKey.current = key;
    const activeAiPayload = aiPayload;
    const activeRecommendation =
      recommendation;

    async function loadDraftAI() {
      setDraftAiAnalysis(null);
      setIsDraftAiLoading(true);
      setDraftAiMessage("");

      try {
        const status = await getAIAdvisorStatus(
          controller.signal,
        );

        if (status.status === "unavailable") {
          setDraftAiMessage(
            "AI context unavailable - using Fantasy IQ numerical recommendation.",
          );
          return;
        }

        const analysis =
          await requestDraftAIAnalysis(
            activeAiPayload,
            controller.signal,
          );
        const finalDecision =
          resolveFinalDraftDecision(
            activeRecommendation,
            analysis,
          );

        setDraftAiAnalysis(analysis);
        setSelectedPlayer(finalDecision.player);

        if (
          finalDecision.source ===
          "ai_override"
        ) {
          setSuccessMessage(
            "Fantasy IQ AI found a stronger contextual option.",
          );
        }
      } catch (error) {
        if (isAbortError(error)) {
          return;
        }
        console.error(error);
        setDraftAiMessage(
          "AI context unavailable - using Fantasy IQ numerical recommendation.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setIsDraftAiLoading(false);
        }
      }
    }

    void loadDraftAI();

    return () => {
      controller.abort();
    };
  }, [recommendation, simulation]);

  useEffect(() => {
    if (
      !simulation ||
      simulation.status !== "completed"
    ) {
      return;
    }

    const key = `${simulation.id}:${simulation.updated_at}`;
    if (lastCompletedKey.current === key) {
      return;
    }

    lastCompletedKey.current = key;
    const timer = window.setTimeout(() => {
      setRecommendation(null);
      setSelectedPlayer(null);
      void loadCompletedDraft(simulation.id);
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadCompletedDraft, simulation]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialData() {
      setIsLoading(true);
      setErrorMessage("");

      try {
        const nextLeagues =
          await listFantasyLeagues(
            controller.signal,
          );
        setLeagues(nextLeagues);

        setSetup((currentSetup) => {
          if (
            currentSetup.selectedLeagueId ||
            nextLeagues.length === 0
          ) {
            return currentSetup;
          }

          const firstLeague = nextLeagues[0];

          return {
            selectedLeagueId: firstLeague.id,
            draftPosition: Math.min(
              currentSetup.draftPosition,
              firstLeague.team_count,
            ),
            simulationName: `${firstLeague.name} Mock Draft`,
          };
        });

        await hydrateStoredSimulation(
          controller.signal,
        );
      } catch (error) {
        if (isAbortError(error)) {
          return;
        }

        console.error(error);
        setErrorMessage(
          getReadableErrorMessage(error),
        );
      } finally {
        setIsLoading(false);
      }
    }

    void loadInitialData();

    return () => controller.abort();
  }, [hydrateStoredSimulation]);

  async function startSimulation() {
    if (!selectedLeague) {
      setErrorMessage(
        "Select a fantasy league before starting a mock draft.",
      );
      return;
    }

    setIsCreating(true);
    setErrorMessage("");
    setSuccessMessage("");

    try {
      const response =
        await createDraftSimulation({
          league_id: selectedLeague.id,
          user_team_id: null,
          name:
            setup.simulationName.trim() ||
            `${selectedLeague.name} Mock Draft`,
          season: DRAFT_ANALYSIS_SEASON,
          draft_position: clampInteger(
            setup.draftPosition,
            1,
            selectedLeague.team_count,
          ),
        });

      setSimulation(response.simulation);
      setResumableSimulation(null);
      setRecommendation(null);
      setSummary(null);
      setGrade(null);
      setOpponents(null);
      writeStoredSimulationId(
        response.simulation.id,
      );
      setSuccessMessage(response.message);
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsCreating(false);
    }
  }

  async function resumeSimulation() {
    if (!resumableSimulation) {
      return;
    }

    setSimulation(resumableSimulation);
    setRecommendation(null);
    setSummary(null);
    setGrade(null);
    setOpponents(null);
    setSuccessMessage("Mock draft resumed.");
  }

  async function draftPlayer(
    player: DraftBoardPlayer,
  ) {
    if (
      !simulation ||
      simulation.status !== "active" ||
      !simulation.current_turn?.is_user_turn ||
      isDrafting
    ) {
      return;
    }

    setIsDrafting(true);
    setErrorMessage("");
    setSuccessMessage("");

    try {
      const response =
        await draftSimulationPlayer(
          simulation.id,
          player.player_id,
        );
      setSimulation(response.simulation);
      setRecommendation(null);
      setSelectedPlayer(null);
      setSuccessMessage(response.message);
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsDrafting(false);
    }
  }

  async function undoLastPick() {
    if (!simulation || simulation.picks.length === 0) {
      return;
    }

    setIsUndoing(true);
    setErrorMessage("");
    setSuccessMessage("");
    lastAdvanceKey.current = "";
    lastRecommendationKey.current = "";

    try {
      const nextSimulation =
        await undoDraftSimulationPick(
          simulation.id,
        );
      setSimulation(nextSimulation);
      setRecommendation(null);
      setSelectedPlayer(null);
      setSuccessMessage("Last pick undone.");
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsUndoing(false);
    }
  }

  async function resetSimulation() {
    if (!simulation) {
      return;
    }

    const confirmed = window.confirm(
      "Restart this mock draft from pick 1?",
    );

    if (!confirmed) {
      return;
    }

    setIsResetting(true);
    setErrorMessage("");
    setSuccessMessage("");
    lastAdvanceKey.current = "";
    lastRecommendationKey.current = "";
    lastCompletedKey.current = "";

    try {
      const nextSimulation =
        await resetDraftSimulation(
          simulation.id,
        );
      setSimulation(nextSimulation);
      setRecommendation(null);
      setSelectedPlayer(null);
      setSummary(null);
      setGrade(null);
      setSuccessMessage("Mock draft restarted.");
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsResetting(false);
    }
  }

  async function cancelSimulation() {
    if (!simulation) {
      return;
    }

    const confirmed = window.confirm(
      "Cancel this mock draft? This marks the simulation cancelled.",
    );

    if (!confirmed) {
      return;
    }

    setIsCancelling(true);
    setErrorMessage("");
    setSuccessMessage("");

    try {
      await cancelDraftSimulation(
        simulation.id,
      );
      clearStoredSimulation();
      setSimulation(null);
      setResumableSimulation(null);
      setRecommendation(null);
      setSelectedPlayer(null);
      setSummary(null);
      setGrade(null);
      setOpponents(null);
      setSuccessMessage("Mock draft cancelled.");
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsCancelling(false);
    }
  }

  function exitDraftRoom() {
    if (simulation) {
      setResumableSimulation(simulation);
      writeStoredSimulationId(simulation.id);
    }

    setSimulation(null);
    setRecommendation(null);
    setSelectedPlayer(null);
    setSummary(null);
    setGrade(null);
    setOpponents(null);
  }

  async function loadOpponents() {
    if (!simulation || opponents) {
      return;
    }

    try {
      const nextOpponents =
        await getDraftSimulationOpponents(
          simulation.id,
        );
      setOpponents(nextOpponents);
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    }
  }

  const isBusy =
    isCreating ||
    isAdvancing ||
    isDrafting ||
    isUndoing ||
    isResetting ||
    isCancelling;

  return (
    <section className="mx-auto max-w-[104rem]">
      <PageHeader
        eyebrow="Mock Draft"
        title="Draft Simulator"
        description="Run a league-aware mock draft with CPU picks and Fantasy IQ recommendations at every turn."
      />

      {errorMessage && (
        <AlertBanner
          tone="error"
          message={errorMessage}
        />
      )}

      {successMessage && (
        <AlertBanner
          tone="success"
          message={successMessage}
        />
      )}

      {isLoading ? (
        <LoadingPanel label="Loading draft simulator..." />
      ) : simulation ? (
        simulation.status === "completed" ? (
          <CompletedDraftView
            simulation={simulation}
            summary={summary}
            grade={grade}
            isLoading={isLoadingCompleted}
            onExit={exitDraftRoom}
            onReset={resetSimulation}
            isResetting={isResetting}
          />
        ) : (
          <DraftRoom
            simulation={simulation}
            recommendation={recommendation}
            draftAiAnalysis={draftAiAnalysis}
            isDraftAiLoading={isDraftAiLoading}
            draftAiMessage={draftAiMessage}
            selectedPlayer={selectedPlayer}
            positionFilter={positionFilter}
            searchQuery={searchQuery}
            activeTab={activeTab}
            opponents={opponents}
            isAdvancing={isAdvancing}
            isDrafting={isDrafting}
            isLoadingRecommendation={
              isLoadingRecommendation
            }
            isUndoing={isUndoing}
            isResetting={isResetting}
            isCancelling={isCancelling}
            isBusy={isBusy}
            onSelectPlayer={setSelectedPlayer}
            onPositionFilterChange={
              setPositionFilter
            }
            onSearchQueryChange={setSearchQuery}
            onActiveTabChange={setActiveTab}
            onDraftPlayer={draftPlayer}
            onUndo={undoLastPick}
            onReset={resetSimulation}
            onCancel={cancelSimulation}
            onExit={exitDraftRoom}
            onLoadOpponents={loadOpponents}
          />
        )
      ) : (
        <SetupView
          leagues={leagues}
          setup={setup}
          selectedLeague={selectedLeague}
          resumableSimulation={
            resumableSimulation
          }
          isCreating={isCreating}
          onSetupChange={setSetup}
          onStart={startSimulation}
          onResume={resumeSimulation}
        />
      )}
    </section>
  );
}

function SetupView({
  leagues,
  setup,
  selectedLeague,
  resumableSimulation,
  isCreating,
  onSetupChange,
  onStart,
  onResume,
}: {
  leagues: FantasyLeague[];
  setup: SetupState;
  selectedLeague: FantasyLeague | null;
  resumableSimulation: DraftSimulationState | null;
  isCreating: boolean;
  onSetupChange: (setup: SetupState) => void;
  onStart: () => void;
  onResume: () => void;
}) {
  function update(values: Partial<SetupState>) {
    const nextSetup = {
      ...setup,
      ...values,
    };

    const teamCount =
      selectedLeague?.team_count ?? 32;

    nextSetup.draftPosition = clampInteger(
      nextSetup.draftPosition,
      1,
      teamCount,
    );

    onSetupChange(nextSetup);
  }

  return (
    <div className="mt-6 grid items-start gap-5 lg:grid-cols-[minmax(0,1.1fr)_minmax(320px,0.9fr)]">
      <div className="surface overflow-hidden">
        <div className="border-b border-neutral-100 px-5 py-5">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-neutral-900 p-3 text-white">
              <ClipboardPenLine size={22} />
            </div>
            <div>
              <h2 className="text-2xl font-black text-neutral-950">
                Mock Draft Setup
              </h2>
              <p className="mt-1 text-sm font-semibold text-neutral-500">
                Select a saved league and your draft slot.
              </p>
            </div>
          </div>
        </div>

        <div className="grid gap-5 p-5">
          {leagues.length === 0 ? (
            <div className="rounded-lg border border-dashed border-neutral-300 bg-neutral-50 p-6 text-center font-semibold text-neutral-500">
              No fantasy leagues are available yet.
            </div>
          ) : (
            <>
              <SettingSelect
                label="Fantasy league"
                value={
                  setup.selectedLeagueId?.toString() ??
                  ""
                }
                onChange={(value) => {
                  const league =
                    leagues.find(
                      (item) =>
                        item.id ===
                        Number(value),
                    ) ?? null;

                  onSetupChange({
                    ...setup,
                    selectedLeagueId:
                      league?.id ?? null,
                    draftPosition:
                      league === null
                        ? 1
                        : Math.min(
                            setup.draftPosition,
                            league.team_count,
                          ),
                    simulationName:
                      league === null
                        ? setup.simulationName
                        : `${league.name} Mock Draft`,
                  });
                }}
              >
                {leagues.map((league) => (
                  <option
                    key={league.id}
                    value={league.id}
                  >
                    {league.name}
                  </option>
                ))}
              </SettingSelect>

              <TextInput
                label="Simulation name"
                value={setup.simulationName}
                onChange={(value) =>
                  update({
                    simulationName: value,
                  })
                }
              />

              <DraftPositionPicker
                teamCount={
                  selectedLeague?.team_count ?? 0
                }
                value={setup.draftPosition}
                onChange={(draftPosition) =>
                  update({
                    draftPosition,
                  })
                }
              />

              <button
                type="button"
                onClick={onStart}
                disabled={
                  isCreating || !selectedLeague
                }
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
              >
                {isCreating ? (
                  <LoaderCircle
                    size={18}
                    className="animate-spin"
                  />
                ) : (
                  <Play size={18} />
                )}
                Start Mock Draft
              </button>
            </>
          )}
        </div>
      </div>

      <div className="space-y-5">
        {resumableSimulation && (
          <div className="rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
            <p className="text-xs font-black uppercase tracking-wider text-red-300">
              Recent Simulation
            </p>
            <h2 className="mt-2 text-2xl font-black">
              {resumableSimulation.name}
            </h2>
            <p className="mt-2 text-sm font-semibold text-neutral-300">
              Pick{" "}
              {
                resumableSimulation.progress
                  .completed_picks
              }{" "}
              of{" "}
              {
                resumableSimulation.progress
                  .total_picks
              }{" "}
              in{" "}
              {
                resumableSimulation.league
                  .league_name
              }
            </p>
            <button
              type="button"
              onClick={onResume}
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
            >
              <Play size={18} />
              Resume Mock Draft
            </button>
          </div>
        )}

        {selectedLeague ? (
          <LeagueSummaryCard
            league={selectedLeague}
          />
        ) : (
          <div className="surface p-5 text-center font-semibold text-neutral-500">
            Select a league to preview its draft settings.
          </div>
        )}
      </div>
    </div>
  );
}

function LeagueSummaryCard({
  league,
}: {
  league: FantasyLeague;
}) {
  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          League Configuration
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          {league.name}
        </h2>
      </div>

      <div className="grid gap-3 p-5 sm:grid-cols-2">
        <StatusMetric
          label="Format"
          value={`${league.team_count}-Team ${formatScoringFormat(league.scoring_format)}`}
        />
        <StatusMetric
          label="Draft"
          value={`${formatDraftType(league.draft_type)} / ${league.draft_rounds} rounds`}
        />
        {getRosterRows(league).map((item) => (
          <StatusMetric
            key={item.label}
            label={item.label}
            value={String(item.count)}
            tone={
              item.count === 0
                ? "muted"
                : "default"
            }
          />
        ))}
      </div>
    </div>
  );
}

function DraftRoom({
  simulation,
  recommendation,
  draftAiAnalysis,
  isDraftAiLoading,
  draftAiMessage,
  selectedPlayer,
  positionFilter,
  searchQuery,
  activeTab,
  opponents,
  isAdvancing,
  isDrafting,
  isLoadingRecommendation,
  isUndoing,
  isResetting,
  isCancelling,
  isBusy,
  onSelectPlayer,
  onPositionFilterChange,
  onSearchQueryChange,
  onActiveTabChange,
  onDraftPlayer,
  onUndo,
  onReset,
  onCancel,
  onExit,
  onLoadOpponents,
}: {
  simulation: DraftSimulationState;
  recommendation: DraftRecommendationResponse | null;
  draftAiAnalysis: AIAdvisorResponse | null;
  isDraftAiLoading: boolean;
  draftAiMessage: string;
  selectedPlayer: DraftBoardPlayer | null;
  positionFilter: PositionFilter;
  searchQuery: string;
  activeTab: ActiveTab;
  opponents: OpponentStyles | null;
  isAdvancing: boolean;
  isDrafting: boolean;
  isLoadingRecommendation: boolean;
  isUndoing: boolean;
  isResetting: boolean;
  isCancelling: boolean;
  isBusy: boolean;
  onSelectPlayer: (
    player: DraftBoardPlayer | null,
  ) => void;
  onPositionFilterChange: (
    filter: PositionFilter,
  ) => void;
  onSearchQueryChange: (query: string) => void;
  onActiveTabChange: (tab: ActiveTab) => void;
  onDraftPlayer: (
    player: DraftBoardPlayer,
  ) => void;
  onUndo: () => void;
  onReset: () => void;
  onCancel: () => void;
  onExit: () => void;
  onLoadOpponents: () => void;
}) {
  const availablePlayers = useMemo(
    () =>
      getAvailablePlayers(
        recommendation,
        simulation.drafted_player_ids,
        positionFilter,
        searchQuery,
      ),
    [
      recommendation,
      simulation.drafted_player_ids,
      positionFilter,
      searchQuery,
    ],
  );

  return (
    <div className="mt-6 space-y-5">
      <DraftStatusBar
        simulation={simulation}
        isAdvancing={isAdvancing}
        isBusy={isBusy}
        onUndo={onUndo}
        onReset={onReset}
        onCancel={onCancel}
        onExit={onExit}
        isUndoing={isUndoing}
        isResetting={isResetting}
        isCancelling={isCancelling}
      />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(280px,0.9fr)_minmax(380px,1.25fr)_minmax(280px,0.9fr)]">
        <div className="space-y-5">
          <RecentPicksPanel
            picks={simulation.picks}
          />
          <AvailablePlayersPanel
            players={availablePlayers}
            recommendedPlayerId={
              recommendation?.recommended_player
                .player_id ?? null
            }
            selectedPlayerId={
              selectedPlayer?.player_id ?? null
            }
            positionFilter={positionFilter}
            searchQuery={searchQuery}
            isUserTurn={
              Boolean(
                simulation.current_turn
                  ?.is_user_turn,
              )
            }
            onPositionFilterChange={
              onPositionFilterChange
            }
            onSearchQueryChange={
              onSearchQueryChange
            }
            onSelectPlayer={onSelectPlayer}
          />
        </div>

        <div className="space-y-5">
          <RecommendationCard
            simulation={simulation}
            recommendation={recommendation}
            aiAnalysis={draftAiAnalysis}
            isAiLoading={isDraftAiLoading}
            aiMessage={draftAiMessage}
            selectedPlayer={selectedPlayer}
            isLoading={isLoadingRecommendation}
            isDrafting={isDrafting}
            onDraftPlayer={onDraftPlayer}
          />

          <SelectedPlayerPanel
            player={selectedPlayer}
            isUserTurn={Boolean(
              simulation.current_turn
                ?.is_user_turn,
            )}
            isDrafting={isDrafting}
            onDraftPlayer={onDraftPlayer}
          />

          <DraftTabs
            activeTab={activeTab}
            onActiveTabChange={onActiveTabChange}
          />

          {activeTab === "players" && (
            <DraftHistory
              picks={simulation.picks}
              userOnly
            />
          )}

          {activeTab === "recent" && (
            <DraftHistory
              picks={simulation.picks}
            />
          )}

          {activeTab === "board" && (
            <AllTeamsPanel
              teams={simulation.teams}
            />
          )}
        </div>

        <div className="space-y-5">
          <UserRosterPanel
            team={simulation.user_team}
            league={simulation.league}
          />
          <AllTeamsPanel
            teams={simulation.teams}
            compact
          />
          <OpponentsPanel
            simulation={simulation}
            opponents={opponents}
            onLoadOpponents={
              onLoadOpponents
            }
          />
        </div>
      </div>
    </div>
  );
}

function DraftStatusBar({
  simulation,
  isAdvancing,
  isBusy,
  isUndoing,
  isResetting,
  isCancelling,
  onUndo,
  onReset,
  onCancel,
  onExit,
}: {
  simulation: DraftSimulationState;
  isAdvancing: boolean;
  isBusy: boolean;
  isUndoing: boolean;
  isResetting: boolean;
  isCancelling: boolean;
  onUndo: () => void;
  onReset: () => void;
  onCancel: () => void;
  onExit: () => void;
}) {
  const turn = simulation.current_turn;
  const clockLabel = getClockLabel(
    simulation,
    isAdvancing,
  );

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 bg-[linear-gradient(180deg,#ffffff,#f8fafc)] px-5 py-5">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-xs font-black uppercase tracking-wider text-red-700">
                {turn?.is_user_turn
                  ? "Your Pick"
                  : "Draft Room"}
              </p>
              <span className="rounded-full bg-neutral-900 px-3 py-1 text-xs font-black uppercase tracking-wide text-white">
                {clockLabel}
              </span>
            </div>
            <h2 className="mt-2 truncate text-2xl font-black text-neutral-950">
              {simulation.name}
            </h2>
          </div>

          <div className="flex flex-wrap gap-2">
            <ActionButton
              label="Undo Last Pick"
              icon={
                isUndoing ? (
                  <LoaderCircle
                    size={16}
                    className="animate-spin"
                  />
                ) : (
                  <Undo2 size={16} />
                )
              }
              onClick={onUndo}
              disabled={
                isBusy ||
                simulation.picks.length === 0
              }
              variant="light"
            />
            <ActionButton
              label="Restart Mock Draft"
              icon={
                isResetting ? (
                  <LoaderCircle
                    size={16}
                    className="animate-spin"
                  />
                ) : (
                  <RotateCcw size={16} />
                )
              }
              onClick={onReset}
              disabled={isBusy}
              variant="light"
            />
            <ActionButton
              label="Exit Draft"
              icon={<DoorOpen size={16} />}
              onClick={onExit}
              disabled={isCancelling}
              variant="light"
            />
            <ActionButton
              label="Cancel Draft"
              icon={
                isCancelling ? (
                  <LoaderCircle
                    size={16}
                    className="animate-spin"
                  />
                ) : (
                  <XCircle size={16} />
                )
              }
              onClick={onCancel}
              disabled={isBusy}
              variant="danger"
            />
          </div>
        </div>
      </div>

      <div className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        <StatusMetric
          label="Round"
          value={String(
            turn?.round ??
              simulation.current_round,
          )}
        />
        <StatusMetric
          label="Pick in round"
          value={
            turn
              ? `${turn.pick_in_round} of ${simulation.league.team_count}`
              : "-"
          }
        />
        <StatusMetric
          label="Overall"
          value={String(
            turn?.overall_pick ??
              simulation.overall_pick,
          )}
        />
        <StatusMetric
          label="Direction"
          value={
            turn
              ? `${formatDraftType(simulation.league.draft_type)} / ${formatDraftDirection(turn.draft_direction)}`
              : formatDraftType(
                  simulation.league.draft_type,
                )
          }
        />
        <StatusMetric
          label="Your slot"
          value={`Pick ${simulation.draft_position}`}
        />
        <StatusMetric
          label="League"
          value={`${simulation.league.team_count}-Team ${formatScoringFormat(simulation.league.scoring_format)}`}
        />
        <StatusMetric
          label="Progress"
          value={`${simulation.progress.completion_percentage.toFixed(0)}% Complete`}
          tone="red"
        />
      </div>
    </div>
  );
}

function RecentPicksPanel({
  picks,
}: {
  picks: DraftSimulationPick[];
}) {
  const recentPicks = picks
    .slice()
    .sort(
      (a, b) =>
        b.overall_pick - a.overall_pick,
    )
    .slice(0, 12);

  return (
    <div className="surface overflow-hidden">
      <PanelHeader
        eyebrow="Recent Picks"
        title="Draft Flow"
      />
      <div className="max-h-[28rem] divide-y divide-neutral-100 overflow-y-auto">
        {recentPicks.length === 0 ? (
          <EmptyPanel message="No picks have been made yet." />
        ) : (
          recentPicks.map((pick) => (
            <PickRow
              key={pick.id}
              pick={pick}
            />
          ))
        )}
      </div>
    </div>
  );
}

function PickRow({
  pick,
}: {
  pick: DraftSimulationPick;
}) {
  return (
    <div
      className={[
        "grid grid-cols-[44px_minmax(0,1fr)] gap-3 px-5 py-3",
        pick.is_user_pick
          ? "bg-red-50"
          : "bg-white",
      ].join(" ")}
    >
      <p className="text-lg font-black text-neutral-950">
        {pick.overall_pick}
      </p>
      <div className="min-w-0">
        <p className="truncate font-black text-neutral-950">
          {pick.is_user_pick
            ? "YOU - "
            : ""}
          {pick.display_name ?? "Unknown Player"}
        </p>
        <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
          {pick.position ?? "NFL"} /{" "}
          {pick.nfl_team ?? "FA"} / Team{" "}
          {pick.fantasy_team_number}
        </p>
      </div>
    </div>
  );
}

function AvailablePlayersPanel({
  players,
  recommendedPlayerId,
  selectedPlayerId,
  positionFilter,
  searchQuery,
  isUserTurn,
  onPositionFilterChange,
  onSearchQueryChange,
  onSelectPlayer,
}: {
  players: DraftBoardPlayer[];
  recommendedPlayerId: string | null;
  selectedPlayerId: string | null;
  positionFilter: PositionFilter;
  searchQuery: string;
  isUserTurn: boolean;
  onPositionFilterChange: (
    filter: PositionFilter,
  ) => void;
  onSearchQueryChange: (query: string) => void;
  onSelectPlayer: (
    player: DraftBoardPlayer,
  ) => void;
}) {
  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Available Players
            </p>
            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              Best Available
            </h2>
          </div>
          <SettingSelect
            label="Position"
            value={positionFilter}
            onChange={(value) =>
              onPositionFilterChange(
                value as PositionFilter,
              )
            }
            compact
          >
            {POSITION_FILTERS.map((position) => (
              <option
                key={position}
                value={position}
              >
                {position === "ALL"
                  ? "All"
                  : position}
              </option>
            ))}
          </SettingSelect>
        </div>

        <div className="relative mt-4">
          <Search
            size={18}
            className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-neutral-500"
          />
          <input
            value={searchQuery}
            onChange={(event) =>
              onSearchQueryChange(
                event.target.value,
              )
            }
            placeholder="Search player name..."
            className="field-control px-4 py-3 pl-11 text-sm font-semibold"
          />
        </div>
      </div>

      <div className="max-h-[38rem] divide-y divide-neutral-100 overflow-y-auto">
        {players.length === 0 ? (
          <EmptyPanel
            message={
              isUserTurn
                ? "No available players match this filter."
                : "Available players load when your pick is reached."
            }
          />
        ) : (
          players.map((player) => (
            <button
              key={player.player_id}
              type="button"
              onClick={() =>
                onSelectPlayer(player)
              }
              className={[
                "grid w-full grid-cols-[minmax(0,1fr)_64px] gap-3 px-5 py-3 text-left transition hover:bg-neutral-50",
                player.player_id ===
                selectedPlayerId
                  ? "bg-neutral-50"
                  : "bg-white",
                player.player_id ===
                recommendedPlayerId
                  ? "border-l-4 border-red-700"
                  : "border-l-4 border-transparent",
              ].join(" ")}
            >
              <div className="min-w-0">
                <div className="flex min-w-0 items-center gap-3">
                  <PlayerAvatar
                    name={player.display_name}
                    headshot={player.headshot}
                    size="sm"
                  />
                  <div className="min-w-0">
                    <p className="truncate font-black text-neutral-950">
                      {player.display_name}
                    </p>
                    <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                      {player.position ?? "NFL"} /{" "}
                      {player.team ?? "FA"} /{" "}
                      {getDraftValueShortLabel(player)}{" "}
                      {formatDraftNumber(
                        getPrimaryDraftPpg(player),
                      )}{" "}
                      / ADP {formatAdpValue(player)}
                    </p>
                    <div className="mt-2">
                      <ByeWeekBadge
                        byeWeek={player.bye_week}
                        showUnavailable
                      />
                    </div>
                  </div>
                </div>
                {player.player_id ===
                  recommendedPlayerId && (
                  <span className="mt-2 inline-flex rounded-full bg-red-700 px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide text-white">
                    Top Recommendation
                  </span>
                )}
              </div>
              <div className="text-right">
                <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
                  VOR
                </p>
                <p className="font-black text-red-700">
                  {formatSignedDraftNumber(
                    player.value_over_replacement,
                  )}
                </p>
                <p className="mt-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
                  Score {formatDraftNumber(player.draft_score)}
                </p>
              </div>
            </button>
          ))
        )}
      </div>
    </div>
  );
}

function RecommendationCard({
  simulation,
  recommendation,
  aiAnalysis,
  isAiLoading,
  aiMessage,
  selectedPlayer,
  isLoading,
  isDrafting,
  onDraftPlayer,
}: {
  simulation: DraftSimulationState;
  recommendation: DraftRecommendationResponse | null;
  aiAnalysis: AIAdvisorResponse | null;
  isAiLoading: boolean;
  aiMessage: string;
  selectedPlayer: DraftBoardPlayer | null;
  isLoading: boolean;
  isDrafting: boolean;
  onDraftPlayer: (
    player: DraftBoardPlayer,
  ) => void;
}) {
  const turn = simulation.current_turn;

  if (isLoading) {
    return (
      <DarkPanelLoading label="Loading Fantasy IQ recommendation..." />
    );
  }

  if (!turn?.is_user_turn) {
    return (
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <p className="text-xs font-black uppercase tracking-wider text-red-300">
          Fantasy IQ Recommendation
        </p>
        <h2 className="mt-2 text-2xl font-black">
          Simulating CPU Picks
        </h2>
        <p className="mt-2 text-sm font-semibold leading-6 text-neutral-300">
          Recommendations appear as soon as your team is on the clock.
        </p>
      </div>
    );
  }

  if (!recommendation) {
    return (
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <p className="text-xs font-black uppercase tracking-wider text-red-300">
          Fantasy IQ Recommendation
        </p>
        <h2 className="mt-2 text-2xl font-black">
          Your Pick
        </h2>
        <p className="mt-2 text-sm font-semibold leading-6 text-neutral-300">
          No recommendation is currently available.
        </p>
      </div>
    );
  }

  const finalDecision =
    resolveFinalDraftDecision(
      recommendation,
      aiAnalysis,
    );
  const player = finalDecision.player;
  const algorithmPlayer =
    recommendation.recommended_player;
  const breakdown =
    player.player_id ===
    algorithmPlayer.player_id
      ? recommendation.score_breakdown
      : buildPlayerScoreBreakdown(player);
  const teamContext =
    recommendation.team_context;
  const comparison =
    recommendation.next_best_comparison;
  const primaryPpgLabel =
    getDraftValueLabel(player);
  const primaryPpg = getPrimaryDraftPpg(player);
  const adpSignal = getAdpSignal(player);

  return (
    <div className="overflow-hidden rounded-lg bg-neutral-900 text-white shadow-sm">
      <div className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs font-black uppercase tracking-wider text-red-300">
            Fantasy IQ Recommendation
          </p>
          <span className="rounded-full border border-red-300/40 bg-red-500/15 px-3 py-1 text-xs font-black uppercase tracking-wide text-red-200">
            {finalDecision.source === "ai_override"
              ? "AI Override"
              : recommendation.recommendation_type.label}
          </span>
        </div>

        <div className="mt-4 flex min-w-0 items-center gap-4">
          <PlayerAvatar
            name={player.display_name}
            headshot={player.headshot}
            size="lg"
          />
          <div className="min-w-0">
            <h2 className="text-2xl font-black leading-tight">
              {player.display_name}
            </h2>
            <p className="mt-1 text-xs font-black uppercase tracking-wide text-neutral-400">
              {player.position} /{" "}
              {player.team ?? "Free Agent"}
            </p>
            <div className="mt-2">
              <ByeWeekBadge
                byeWeek={player.bye_week}
                showUnavailable
              />
            </div>
            <p className="mt-2 text-lg font-black text-red-300">
              {primaryPpgLabel}{" "}
              {formatDraftNumber(primaryPpg)}
            </p>
            <p className="mt-1 text-sm font-black">
              Fantasy IQ Score{" "}
              {breakdown.final_draft_score.toFixed(
                2,
              )}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="rounded-full bg-white/10 px-2.5 py-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-300">
                {getProjectionStatusLabel(player)}
              </span>
              {player.position_rank && (
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-300">
                  {player.position_rank}
                </span>
              )}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onDraftPlayer(player)}
          disabled={
            isDrafting ||
            simulation.status !== "active" ||
            !turn.is_user_turn
          }
          className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-500"
        >
          {isDrafting &&
          selectedPlayer?.player_id ===
            player.player_id ? (
            <LoaderCircle
              size={17}
              className="animate-spin"
            />
          ) : (
            <Check size={17} />
          )}
          Draft Player
        </button>

        <DraftAiStatus
          aiAnalysis={aiAnalysis}
          isAiLoading={isAiLoading}
          aiMessage={aiMessage}
          finalPlayer={player}
          source={finalDecision.source}
        />

        <div className="mt-5 grid gap-2 sm:grid-cols-2">
          <ContextPill
            label="Biggest need"
            value={teamContext.biggest_need ?? "-"}
          />
          <ContextPill
            label="Starter completion"
            value={teamContext.starter_completion}
          />
          <ContextPill
            label="Position rank"
            value={formatOptionalText(
              player.position_rank,
            )}
          />
          <ContextPill
            label="ADP"
            value={formatAdpValue(player)}
          />
          <ContextPill
            label="VOR"
            value={formatSignedDraftNumber(
              player.value_over_replacement,
            )}
          />
          <ContextPill
            label="Market signal"
            value={adpSignal ?? "-"}
          />
        </div>

        <ul className="mt-4 space-y-2 text-sm leading-6 text-neutral-200">
          {recommendation.reason_points.map(
            (reason) => (
              <li
                key={reason}
                className="flex gap-2"
              >
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-red-300" />
                <span>{reason}</span>
              </li>
            ),
          )}
        </ul>

        {comparison.alternative_player_name && (
          <div className="mt-4 rounded-lg border border-white/10 bg-white/10 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-neutral-400">
              Why not{" "}
              {
                comparison.alternative_player_name
              }
              ?
            </p>
            <p className="mt-2 text-sm leading-6 text-neutral-300">
              {comparison.explanation}
            </p>
          </div>
        )}

        <details className="mt-4 rounded-lg bg-white/10 p-4">
          <summary className="cursor-pointer text-sm font-black uppercase tracking-wide">
            View numerical model
          </summary>
          <div className="mt-4 space-y-5">
            {finalDecision.source ===
              "ai_override" && (
              <div>
                <p className="text-xs font-black uppercase tracking-wide text-neutral-400">
                  Algorithm Pick
                </p>
                <p className="mt-1 text-sm font-black">
                  {algorithmPlayer.display_name}
                </p>
              </div>
            )}
            <div>
              <p className="text-xs font-black uppercase tracking-wide text-neutral-400">
                Player Valuation
              </p>
              <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
                <ContextPill
                  label={primaryPpgLabel}
                  value={formatDraftNumber(primaryPpg)}
                />
                <ContextPill
                  label={getHistoricalComparisonLabel(
                    player,
                  )}
                  value={formatDraftNumber(
                    player.historical_ppg ??
                      player.previous_season_ppg,
                  )}
                />
                <ContextPill
                  label="Projection change"
                  value={formatSignedDraftNumber(
                    getProjectionDelta(player),
                  )}
                />
                <ContextPill
                  label="Projection source"
                  value={getProjectionSourceLabel(
                    player,
                  )}
                />
                <ContextPill
                  label="Overall rank"
                  value={formatRank(
                    player.overall_rank,
                  )}
                />
                <ContextPill
                  label="Tier"
                  value={formatDraftNumber(
                    player.tier,
                    0,
                  )}
                />
                <ContextPill
                  label="Replacement level"
                  value={formatDraftNumber(
                    player.replacement_level,
                  )}
                />
                <ContextPill
                  label="ADP value"
                  value={formatSignedDraftNumber(
                    player.adp_difference,
                    1,
                  )}
                />
              </div>
            </div>
            <div className="grid gap-2 text-sm sm:grid-cols-2">
              <ScoreBreakdownRow
                label="Player value"
                value={breakdown.player_value}
              />
              <ScoreBreakdownRow
                label="Roster need bonus"
                value={
                  breakdown.roster_need_bonus
                }
                showSign
              />
              <ScoreBreakdownRow
                label="Scarcity bonus"
                value={
                  breakdown.positional_scarcity_bonus
                }
                showSign
              />
              <ScoreBreakdownRow
                label="Draft context"
                value={
                  breakdown.round_strategy_adjustment
                }
                showSign
              />
              <ScoreBreakdownRow
                label="Overload penalty"
                value={
                  -breakdown.positional_overload_penalty
                }
                showSign
              />
              <ScoreBreakdownRow
                label="Final score"
                value={
                  breakdown.final_draft_score
                }
                strong
              />
            </div>

            <div className="grid gap-2 text-sm sm:grid-cols-2">
              <ContextPill
                label="Strongest"
                value={
                  teamContext.strongest_position ??
                  "-"
                }
              />
              <ContextPill
                label="Weakest"
                value={
                  teamContext.weakest_position ??
                  "-"
                }
              />
              <ContextPill
                label="Bench depth"
                value={
                  teamContext.bench_depth_label
                }
              />
              <ContextPill
                label="Open starter slots"
                value={String(
                  teamContext.open_starter_slots,
                )}
              />
            </div>
          </div>
        </details>
      </div>
    </div>
  );
}

function DraftAiStatus({
  aiAnalysis,
  isAiLoading,
  aiMessage,
  finalPlayer,
  source,
}: {
  aiAnalysis: AIAdvisorResponse | null;
  isAiLoading: boolean;
  aiMessage: string;
  finalPlayer: DraftBoardPlayer;
  source: "algorithm" | "ai_override";
}) {
  if (isAiLoading) {
    return (
      <p className="mt-4 text-sm font-semibold text-neutral-300">
        Analyzing matchup, usage and roster context...
      </p>
    );
  }

  if (source === "ai_override" && aiAnalysis) {
    return (
      <div className="mt-4 rounded-lg border border-red-300/30 bg-red-500/15 p-4">
        <p className="text-xs font-black uppercase tracking-wide text-red-200">
          AI contextual pick
        </p>
        <p className="mt-2 text-sm leading-6 text-neutral-200">
          Contextual analysis favors{" "}
          <span className="font-black">
            {finalPlayer.display_name}
          </span>
          .
        </p>
        <p className="mt-2 text-xs font-black uppercase tracking-wide text-red-200">
          {getDraftValueLabel(finalPlayer)}{" "}
          {formatDraftNumber(
            getPrimaryDraftPpg(finalPlayer),
          )}
        </p>
        <p className="mt-2 text-xs font-black uppercase tracking-wide text-red-200">
          Confidence{" "}
          {Math.round(
            aiAnalysis.result.confidence * 100,
          )}
          %
        </p>
      </div>
    );
  }

  if (
    aiAnalysis?.result
      .agreement_with_algorithm === "agree"
  ) {
    return (
      <p className="mt-4 text-sm font-semibold text-neutral-300">
        AI confirms the current Fantasy IQ pick.
      </p>
    );
  }

  if (
    aiAnalysis?.result
      .agreement_with_algorithm === "uncertain"
  ) {
    return (
      <p className="mt-4 text-sm font-semibold text-neutral-300">
        AI sees competing contextual factors and keeps the current pick.
      </p>
    );
  }

  if (aiMessage) {
    return (
      <p className="mt-4 text-sm font-semibold text-neutral-300">
        {aiMessage}
      </p>
    );
  }

  return null;
}

function SelectedPlayerPanel({
  player,
  isUserTurn,
  isDrafting,
  onDraftPlayer,
}: {
  player: DraftBoardPlayer | null;
  isUserTurn: boolean;
  isDrafting: boolean;
  onDraftPlayer: (
    player: DraftBoardPlayer,
  ) => void;
}) {
  if (!player) {
    return (
      <div className="surface p-5 text-center font-semibold text-neutral-500">
        Select an available player to inspect draft details.
      </div>
    );
  }

  return (
    <div className="surface overflow-hidden">
      <PanelHeader
        eyebrow="Selected Player"
        title={player.display_name}
      />
      <div className="grid gap-3 p-5 sm:grid-cols-2">
        <StatusMetric
          label="Position"
          value={player.position ?? "-"}
        />
        <StatusMetric
          label="NFL team"
          value={player.team ?? "Free Agent"}
        />
        <StatusMetric
          label="Bye"
          value={
            player.bye_week
              ? `Week ${player.bye_week}`
              : "-"
          }
        />
        <StatusMetric
          label={getDraftValueLabel(player)}
          value={formatDraftNumber(
            getPrimaryDraftPpg(player),
          )}
        />
        <StatusMetric
          label="Fantasy IQ Score"
          value={formatDraftNumber(
            player.draft_score,
          )}
          tone="red"
        />
        <StatusMetric
          label="Position rank"
          value={formatOptionalText(
            player.position_rank,
          )}
        />
        <StatusMetric
          label="ADP"
          value={formatAdpValue(player)}
        />
        <StatusMetric
          label="VOR"
          value={formatSignedDraftNumber(
            player.value_over_replacement,
          )}
        />
        <StatusMetric
          label={getHistoricalComparisonLabel(player)}
          value={formatDraftNumber(
            player.historical_ppg ??
              player.previous_season_ppg,
          )}
        />
        <StatusMetric
          label="Projection status"
          value={getProjectionStatusLabel(player)}
        />
      </div>
      <div className="border-t border-neutral-100 p-5">
        <p className="text-sm leading-6 text-neutral-600">
          {player.explanation}
        </p>
        <button
          type="button"
          onClick={() => onDraftPlayer(player)}
          disabled={!isUserTurn || isDrafting}
          className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
        >
          {isDrafting ? (
            <LoaderCircle
              size={17}
              className="animate-spin"
            />
          ) : (
            <Check size={17} />
          )}
          Draft Player
        </button>
      </div>
    </div>
  );
}

function UserRosterPanel({
  team,
  league,
}: {
  team: DraftSimulationTeamState | null;
  league: DraftSimulationLeagueContext;
}) {
  const rosterSlots = buildSimulatedRosterSlots(
    league,
    team?.players ?? [],
  );
  const starterSlots = rosterSlots.filter(
    (slot) => slot.isStarter,
  );
  const benchSlots = rosterSlots.filter(
    (slot) => !slot.isStarter,
  );
  const filledStarterCount =
    starterSlots.filter((slot) => slot.player)
      .length;
  const filledBenchCount =
    benchSlots.filter((slot) => slot.player).length;
  const openStarterLabels = starterSlots
    .filter((slot) => !slot.player)
    .map((slot) => slot.label);
  const rosterCount =
    team?.total_players ??
    (team?.players.length ?? 0);

  const summaryItems = [
    {
      label: "Starters",
      value: `${filledStarterCount}/${starterSlots.length}`,
      tone:
        openStarterLabels.length > 0
          ? "need"
          : "set",
    },
    {
      label: "Bench",
      value: `${filledBenchCount}/${benchSlots.length}`,
      tone: "set",
    },
    {
      label: "Total",
      value: String(rosterCount),
      tone: "set",
    },
  ];

  const renderSlot = (
    slot: SimulatedRosterSlot,
  ) => (
    <div
      key={`${slot.label}-${slot.player?.player_id ?? "open"}`}
      className={[
        "flex min-h-[56px] items-center justify-between gap-3 rounded-lg border px-3 py-2",
        slot.player
          ? "border-neutral-200 bg-white"
          : "border-dashed border-neutral-300 bg-neutral-50",
      ].join(" ")}
    >
      <div className="min-w-0">
        <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
          {slot.label}
        </p>
        {slot.player ? (
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <p className="truncate text-sm font-black text-neutral-950">
              {slot.player.display_name}
            </p>
            <ByeWeekBadge
              byeWeek={slot.player.bye_week}
              showUnavailable
            />
          </div>
        ) : (
          <p className="text-sm font-semibold text-neutral-500">
            Open
          </p>
        )}
      </div>
      {slot.player ? (
        <span className="shrink-0 rounded-full bg-neutral-100 px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-600">
          {slot.player.position ?? "NFL"} / Pick{" "}
          {slot.player.overall_pick}
        </span>
      ) : null}
    </div>
  );

  return (
    <div className="surface overflow-hidden">
      <PanelHeader
        eyebrow="My Roster"
        title="Lineup & Bench"
      />

      <div className="grid gap-5 p-5">
        <div className="grid gap-2 sm:grid-cols-3">
          {summaryItems.map((item) => (
            <div
              key={item.label}
              className={[
                "rounded-lg border px-3 py-2",
                item.tone === "need"
                  ? "border-red-200 bg-red-50"
                  : "border-neutral-200 bg-neutral-50",
              ].join(" ")}
            >
              <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
                {item.label}
              </p>
              <p
                className={[
                  "mt-1 text-lg font-black",
                  item.tone === "need"
                    ? "text-red-700"
                    : "text-neutral-950",
                ].join(" ")}
              >
                {item.value}
              </p>
            </div>
          ))}
        </div>

        {openStarterLabels.length > 0 ? (
          <div
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2"
          >
            <p className="text-xs font-black uppercase tracking-wide text-red-700">
              Open starters
            </p>
            <p className="mt-1 text-sm font-semibold text-red-900">
              {openStarterLabels.join(", ")}
            </p>
          </div>
        ) : null}

        <div>
          <div className="mb-2 flex items-center justify-between gap-3">
            <h3 className="text-xs font-black uppercase tracking-wide text-neutral-950">
              Starting Lineup
            </h3>
            <span className="text-xs font-bold text-neutral-500">
              1 DST / 1 K
            </span>
          </div>
          <div className="grid gap-2">
            {starterSlots.map(renderSlot)}
          </div>
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between gap-3">
            <h3 className="text-xs font-black uppercase tracking-wide text-neutral-950">
              Bench
            </h3>
            <span className="text-xs font-bold text-neutral-500">
              Depth spots
            </span>
          </div>
          <div className="grid gap-2">
            {benchSlots.map(renderSlot)}
          </div>
        </div>
      </div>
    </div>
  );
}

function AllTeamsPanel({
  teams,
  compact = false,
}: {
  teams: DraftSimulationTeamState[];
  compact?: boolean;
}) {
  const visibleTeams = compact
    ? teams.slice(0, 6)
    : teams;

  return (
    <div className="surface overflow-hidden">
      <PanelHeader
        eyebrow="Draft Board"
        title={
          compact
            ? "All Teams Snapshot"
            : "All Teams"
        }
      />
      <div className="grid gap-3 p-5">
        {visibleTeams.map((team) => (
          <details
            key={team.fantasy_team_number}
            className={[
              "rounded-lg border p-3",
              team.is_user_team
                ? "border-red-200 bg-red-50"
                : "border-neutral-200 bg-neutral-50",
            ].join(" ")}
            open={!compact && team.is_user_team}
          >
            <summary className="flex cursor-pointer list-none items-center justify-between gap-3">
              <div>
                <p className="font-black text-neutral-950">
                  Team{" "}
                  {team.fantasy_team_number}
                  {team.is_user_team
                    ? " - YOU"
                    : ""}
                </p>
                <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                  {formatPositionCounts(
                    team.position_counts,
                  )}
                </p>
              </div>
              <ChevronDown
                size={18}
                className="shrink-0 text-neutral-500"
              />
            </summary>
            <div className="mt-3 space-y-2">
              {team.players.length === 0 ? (
                <p className="text-sm font-semibold text-neutral-500">
                  No players drafted.
                </p>
              ) : (
                team.players.map((player) => (
                  <RosterPlayerRow
                    key={`${team.fantasy_team_number}-${player.player_id}`}
                    name={player.display_name}
                    meta={`${player.position ?? "NFL"} / ${player.nfl_team ?? "FA"} / Pick ${player.overall_pick}`}
                    byeWeek={player.bye_week}
                  />
                ))
              )}
            </div>
          </details>
        ))}
      </div>
    </div>
  );
}

function OpponentsPanel({
  simulation,
  opponents,
  onLoadOpponents,
}: {
  simulation: DraftSimulationState;
  opponents: OpponentStyles | null;
  onLoadOpponents: () => void;
}) {
  return (
    <details
      className="surface p-5"
      onToggle={(event) => {
        if (
          event.currentTarget.open &&
          !opponents
        ) {
          void onLoadOpponents();
        }
      }}
    >
      <summary className="cursor-pointer text-sm font-black uppercase tracking-wide text-neutral-950">
        Opponent Personalities
      </summary>
      <div className="mt-4 grid gap-2">
        {opponents ? (
          Object.entries(opponents).map(
            ([teamNumber, style]) => (
              <div
                key={teamNumber}
                className="flex items-center justify-between gap-3 rounded-lg bg-neutral-50 px-3 py-2"
              >
                <p className="font-black text-neutral-950">
                  Team {teamNumber}
                </p>
                <span
                  className={[
                    "rounded-full px-2 py-1 text-[0.68rem] font-black uppercase tracking-wide",
                    Number(teamNumber) ===
                    simulation.draft_position
                      ? "bg-red-700 text-white"
                      : "bg-neutral-900 text-white",
                  ].join(" ")}
                >
                  {formatOpponentStyle(style)}
                </span>
              </div>
            ),
          )
        ) : (
          <p className="text-sm font-semibold text-neutral-500">
            Loading opponent styles...
          </p>
        )}
      </div>
    </details>
  );
}

function DraftTabs({
  activeTab,
  onActiveTabChange,
}: {
  activeTab: ActiveTab;
  onActiveTabChange: (tab: ActiveTab) => void;
}) {
  const tabs: Array<{
    label: string;
    value: ActiveTab;
  }> = [
    {
      label: "My Picks",
      value: "players",
    },
    {
      label: "Draft History",
      value: "recent",
    },
    {
      label: "All Teams",
      value: "board",
    },
  ];

  return (
    <div className="flex rounded-lg border border-neutral-200 bg-white p-1 shadow-sm">
      {tabs.map((tab) => (
        <button
          key={tab.value}
          type="button"
          onClick={() =>
            onActiveTabChange(tab.value)
          }
          className={[
            "min-h-10 flex-1 rounded-md px-3 py-2 text-xs font-black uppercase tracking-wide transition",
            activeTab === tab.value
              ? "bg-neutral-900 text-white"
              : "text-neutral-600 hover:bg-neutral-100 hover:text-neutral-950",
          ].join(" ")}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

function DraftHistory({
  picks,
  userOnly = false,
}: {
  picks: DraftSimulationPick[];
  userOnly?: boolean;
}) {
  const visiblePicks = picks.filter(
    (pick) => !userOnly || pick.is_user_pick,
  );

  return (
    <div className="surface overflow-hidden">
      <PanelHeader
        eyebrow={
          userOnly
            ? "Draft History"
            : "Full Board"
        }
        title={
          userOnly ? "My Picks" : "All Picks"
        }
      />
      <div className="max-h-96 divide-y divide-neutral-100 overflow-y-auto">
        {visiblePicks.length === 0 ? (
          <EmptyPanel
            message={
              userOnly
                ? "You have not drafted a player yet."
                : "No picks recorded."
            }
          />
        ) : (
          visiblePicks.map((pick) => (
            <div
              key={pick.id}
              className="grid gap-2 px-5 py-3 sm:grid-cols-[80px_minmax(0,1fr)_72px]"
            >
              <p className="text-xs font-black uppercase tracking-wide text-red-700">
                Round {pick.round}
              </p>
              <div className="min-w-0">
                <p className="truncate font-black text-neutral-950">
                  {pick.overall_pick}.{" "}
                  {pick.display_name ??
                    "Unknown Player"}
                </p>
                <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                  {pick.position ?? "NFL"} /{" "}
                  {pick.nfl_team ?? "FA"} / Team{" "}
                  {pick.fantasy_team_number}
                </p>
              </div>
              <p className="text-right text-xs font-black uppercase tracking-wide text-neutral-500">
                Pick {pick.pick_in_round}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function CompletedDraftView({
  simulation,
  summary,
  grade,
  isLoading,
  isResetting,
  onExit,
  onReset,
}: {
  simulation: DraftSimulationState;
  summary: DraftSimulationSummary | null;
  grade: DraftSimulationGrade | null;
  isLoading: boolean;
  isResetting: boolean;
  onExit: () => void;
  onReset: () => void;
}) {
  const userPicks = simulation.picks.filter(
    (pick) => pick.is_user_pick,
  );

  return (
    <div className="mt-6 space-y-5">
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-300">
              Draft Complete
            </p>
            <h2 className="mt-2 text-4xl font-black">
              {grade?.grade ?? "-"}
            </h2>
            <p className="mt-2 text-sm font-semibold text-neutral-300">
              {grade?.note ??
                "Draft grade evaluates roster construction and league-aware analytics, not future season outcomes."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <ActionButton
              label="Exit Draft"
              icon={<DoorOpen size={16} />}
              onClick={onExit}
              variant="light"
            />
            <ActionButton
              label="Restart Mock Draft"
              icon={
                isResetting ? (
                  <LoaderCircle
                    size={16}
                    className="animate-spin"
                  />
                ) : (
                  <RotateCcw size={16} />
                )
              }
              onClick={onReset}
              disabled={isResetting}
              variant="danger"
            />
          </div>
        </div>
      </div>

      {isLoading ? (
        <LoadingPanel label="Loading completed draft summary..." />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
          <div className="surface overflow-hidden">
            <PanelHeader
              eyebrow="Draft Grade"
              title="Scorecard"
            />
            <div className="grid gap-3 p-5 sm:grid-cols-2">
              <StatusMetric
                label="Score"
                value={
                  grade?.score.toFixed(2) ?? "-"
                }
                tone="red"
              />
              <StatusMetric
                label="Starter completion"
                value={
                  grade?.starter_completion_score.toFixed(
                    2,
                  ) ?? "-"
                }
              />
              <StatusMetric
                label="Roster balance"
                value={
                  grade?.roster_balance_score.toFixed(
                    2,
                  ) ?? "-"
                }
              />
              <StatusMetric
                label="Roster completion"
                value={
                  grade?.roster_completion_score.toFixed(
                    2,
                  ) ?? "-"
                }
              />
              <StatusMetric
                label="Biggest remaining need"
                value={
                  grade?.biggest_remaining_need ??
                  "-"
                }
              />
              <StatusMetric
                label="Draft position"
                value={`Pick ${summary?.draft_position ?? simulation.draft_position}`}
              />
              <StatusMetric
                label="Total picks"
                value={String(
                  summary?.total_picks ??
                    simulation.picks.length,
                )}
              />
              <StatusMetric
                label="User picks"
                value={String(
                  summary?.user_pick_count ??
                    userPicks.length,
                )}
              />
            </div>
          </div>

          <UserRosterPanel
            team={
              summary?.user_roster ??
              simulation.user_team
            }
            league={simulation.league}
          />
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <DraftHistory
          picks={userPicks}
          userOnly={false}
        />
        <AllTeamsPanel
          teams={simulation.teams}
        />
      </div>
    </div>
  );
}

function DraftPositionPicker({
  teamCount,
  value,
  onChange,
}: {
  teamCount: number;
  value: number;
  onChange: (value: number) => void;
}) {
  const positions = Array.from(
    {
      length: teamCount,
    },
    (_, index) => index + 1,
  );

  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        Draft position
      </label>
      <div className="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-8">
        {positions.map((position) => (
          <button
            key={position}
            type="button"
            onClick={() => onChange(position)}
            className={[
              "min-h-11 rounded-lg border px-3 py-2 text-sm font-black transition",
              value === position
                ? "border-red-700 bg-red-700 text-white"
                : "border-neutral-200 bg-white text-neutral-800 hover:bg-neutral-50",
            ].join(" ")}
          >
            {position}
          </button>
        ))}
      </div>
    </div>
  );
}

function PanelHeader({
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

function LoadingPanel({
  label,
}: {
  label: string;
}) {
  return (
    <div className="surface mt-6 flex min-h-64 items-center justify-center">
      <div className="flex items-center gap-3 font-semibold text-neutral-600">
        <LoaderCircle
          className="animate-spin"
          size={24}
        />
        {label}
      </div>
    </div>
  );
}

function DarkPanelLoading({
  label,
}: {
  label: string;
}) {
  return (
    <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
      <div className="flex items-center gap-3 font-semibold text-neutral-300">
        <LoaderCircle
          className="animate-spin"
          size={22}
        />
        {label}
      </div>
    </div>
  );
}

function EmptyPanel({
  message,
}: {
  message: string;
}) {
  return (
    <div className="p-6 text-center font-semibold text-neutral-500">
      {message}
    </div>
  );
}

function AlertBanner({
  tone,
  message,
}: {
  tone: "error" | "success";
  message: string;
}) {
  return (
    <div
      className={[
        "mt-5 flex items-start gap-3 rounded-lg border px-5 py-4 font-semibold shadow-sm",
        tone === "error"
          ? "border-red-200 bg-red-50 text-red-700"
          : "border-green-200 bg-green-50 text-green-700",
      ].join(" ")}
    >
      {tone === "error" ? (
        <AlertCircle
          size={18}
          className="mt-0.5 shrink-0"
        />
      ) : (
        <Check
          size={18}
          className="mt-0.5 shrink-0"
        />
      )}
      <p>{message}</p>
    </div>
  );
}

function StatusMetric({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: string;
  tone?: "default" | "red" | "muted";
}) {
  const className =
    tone === "red"
      ? "bg-red-700 text-white"
      : tone === "muted"
        ? "bg-neutral-100 text-neutral-500"
        : "bg-neutral-50 text-neutral-950";

  return (
    <div className={`rounded-lg px-3 py-3 ${className}`}>
      <p
        className={[
          "text-[0.68rem] font-black uppercase tracking-wide",
          tone === "default" || tone === "muted"
            ? "text-neutral-500"
            : "text-white/70",
        ].join(" ")}
      >
        {label}
      </p>
      <p className="mt-1 break-words font-black">
        {value}
      </p>
    </div>
  );
}

function ContextPill({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-white/10 bg-white/10 px-3 py-3">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-400">
        {label}
      </p>
      <p className="mt-1 font-black text-white">
        {value}
      </p>
    </div>
  );
}

function ScoreBreakdownRow({
  label,
  value,
  showSign = false,
  strong = false,
}: {
  label: string;
  value: number;
  showSign?: boolean;
  strong?: boolean;
}) {
  const formatted = showSign
    ? formatSignedNumber(value)
    : value.toFixed(2);

  return (
    <div
      className={[
        "flex items-center justify-between gap-3 rounded-lg px-3 py-2",
        strong
          ? "bg-red-700 text-white"
          : "bg-white/10 text-neutral-200",
      ].join(" ")}
    >
      <span className="text-xs font-black uppercase tracking-wide">
        {label}
      </span>
      <span className="font-black">
        {formatted}
      </span>
    </div>
  );
}

function RosterPlayerRow({
  name,
  meta,
  byeWeek,
}: {
  name: string;
  meta: string;
  byeWeek?: number | null;
}) {
  return (
    <div className="rounded-lg bg-white px-3 py-2 shadow-sm">
      <p className="truncate font-black text-neutral-950">
        {name}
      </p>
      <div className="mt-1 flex flex-wrap items-center gap-2">
        <p className="text-xs font-bold uppercase tracking-wide text-neutral-500">
          {meta}
        </p>
        <ByeWeekBadge
          byeWeek={byeWeek ?? null}
          showUnavailable
        />
      </div>
    </div>
  );
}

function ActionButton({
  label,
  icon,
  onClick,
  disabled = false,
  variant,
}: {
  label: string;
  icon: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  variant: "light" | "danger";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={[
        "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-black uppercase tracking-wide transition disabled:cursor-not-allowed disabled:opacity-60",
        variant === "danger"
          ? "bg-red-700 text-white hover:bg-red-800"
          : "border border-neutral-200 bg-white text-neutral-800 hover:bg-neutral-50",
      ].join(" ")}
    >
      {icon}
      {label}
    </button>
  );
}

function TextInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>
      <input
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
        className="field-control px-4 py-3 font-semibold"
      />
    </div>
  );
}

function SettingSelect({
  label,
  value,
  onChange,
  children,
  compact = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: React.ReactNode;
  compact?: boolean;
}) {
  return (
    <div className={compact ? "w-32" : ""}>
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

function getAvailablePlayers(
  recommendation: DraftRecommendationResponse | null,
  draftedPlayerIds: string[],
  positionFilter: PositionFilter,
  searchQuery: string,
) {
  if (!recommendation) {
    return [];
  }

  const drafted = new Set(draftedPlayerIds);
  const playersById = new Map<
    string,
    DraftBoardPlayer
  >();

  [
    recommendation.recommended_player,
    ...recommendation.best_available,
    ...recommendation.alternatives,
  ].forEach((player) => {
    if (!drafted.has(player.player_id)) {
      playersById.set(player.player_id, player);
    }
  });

  const normalizedSearch =
    searchQuery.trim().toLowerCase();

  return Array.from(playersById.values())
    .filter((player) => {
      if (
        positionFilter !== "ALL" &&
        player.position !== positionFilter
      ) {
        return false;
      }

      if (!normalizedSearch) {
        return true;
      }

      return [
        player.display_name,
        player.position ?? "",
        player.team ?? "",
      ]
        .join(" ")
        .toLowerCase()
        .includes(normalizedSearch);
    })
    .sort(
      (a, b) =>
        b.draft_score - a.draft_score,
    );
}

function buildSimulatedRosterSlots(
  league: Pick<
    DraftSimulationLeagueContext,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
    | "bench_slots"
  >,
  players: DraftSimulationRosterPlayer[],
): SimulatedRosterSlot[] {
  const starterSlots = buildStarterSlotLabels(
    league,
  ).map<SimulatedRosterSlot>((label) => ({
    label,
    isStarter: true,
    player: null,
  }));
  const benchSlots = Array.from<
    unknown,
    SimulatedRosterSlot
  >(
    {
      length: Math.max(
        Number(league.bench_slots),
        0,
      ),
    },
    (_, index) => ({
      label: `BENCH-${index + 1}`,
      isStarter: false,
      player: null,
    }),
  );
  const rosterSlots = [
    ...starterSlots,
    ...benchSlots,
  ];

  const sortedPlayers = [...players].sort(
    (a, b) =>
      a.overall_pick - b.overall_pick,
  );

  sortedPlayers.forEach((player) => {
    const starterSlot = starterSlots.find(
      (slot) =>
        !slot.player &&
        isEligibleForRosterSlot(
          player.position,
          slot.label,
        ),
    );

    if (starterSlot) {
      starterSlot.player = player;
      return;
    }

    const benchSlot = benchSlots.find(
      (slot) => !slot.player,
    );

    if (benchSlot) {
      benchSlot.player = player;
      return;
    }

    const overflowBenchCount =
      rosterSlots.filter(
        (slot) => !slot.isStarter,
      ).length + 1;

    rosterSlots.push({
      label: `BENCH-${overflowBenchCount}`,
      isStarter: false,
      player,
    });
  });

  return rosterSlots;
}

function buildStarterSlotLabels(
  league: Pick<
    DraftSimulationLeagueContext,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
  >,
) {
  const slots: string[] = [];

  const addSlots = (
    label: string,
    count: number,
  ) => {
    for (
      let index = 1;
      index <= Math.max(Number(count), 0);
      index += 1
    ) {
      slots.push(`${label}-${index}`);
    }
  };

  addSlots("QB", league.qb_slots);
  addSlots("RB", league.rb_slots);
  addSlots("WR", league.wr_slots);
  addSlots("TE", league.te_slots);
  addSlots("FLEX", league.flex_slots);
  addSlots(
    "SUPERFLEX",
    league.superflex_slots,
  );
  addSlots("DST", league.dst_slots);
  addSlots("K", 1);

  return slots;
}

function isEligibleForRosterSlot(
  position: string | null | undefined,
  slotLabel: string,
) {
  const normalizedPosition =
    normalizeDraftPosition(position);
  const slotPosition =
    slotLabel.split("-")[0] ?? "";

  if (slotPosition === "FLEX") {
    return [
      "RB",
      "WR",
      "TE",
    ].includes(normalizedPosition);
  }

  if (slotPosition === "SUPERFLEX") {
    return [
      "QB",
      "RB",
      "WR",
      "TE",
    ].includes(normalizedPosition);
  }

  return normalizedPosition === slotPosition;
}

function normalizeDraftPosition(
  position: string | null | undefined,
) {
  const normalized =
    position?.toUpperCase() ?? "";

  return normalized === "DEF"
    ? "DST"
    : normalized;
}

function getRosterRows(
  league: Pick<
    DraftSimulationLeagueContext,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
    | "bench_slots"
  >,
) {
  return [
    {
      label: "QB",
      count: league.qb_slots,
    },
    {
      label: "RB",
      count: league.rb_slots,
    },
    {
      label: "WR",
      count: league.wr_slots,
    },
    {
      label: "TE",
      count: league.te_slots,
    },
    {
      label: "FLEX",
      count: league.flex_slots,
    },
    {
      label: "SUPERFLEX",
      count: league.superflex_slots,
    },
    {
      label: "DST",
      count: league.dst_slots,
    },
    {
      label: "K",
      count: 1,
    },
    {
      label: "Bench",
      count: league.bench_slots,
    },
  ];
}

function getClockLabel(
  simulation: DraftSimulationState,
  isAdvancing: boolean,
) {
  if (simulation.status === "completed") {
    return "Draft Complete";
  }

  if (simulation.status === "cancelled") {
    return "Draft Cancelled";
  }

  if (isAdvancing) {
    return "Simulating CPU Picks";
  }

  const turn = simulation.current_turn;

  if (!turn) {
    return "Draft Complete";
  }

  if (turn.is_user_turn) {
    return "YOUR PICK";
  }

  return `Team ${turn.fantasy_team_number} is on the clock`;
}

function formatScoringFormat(
  scoringFormat: string,
) {
  if (scoringFormat === "standard") {
    return "Standard";
  }

  if (scoringFormat === "half_ppr") {
    return "Half PPR";
  }

  return "PPR";
}

function formatDraftType(draftType: string) {
  return draftType === "linear"
    ? "Linear"
    : "Snake";
}

function formatDraftDirection(
  direction: string,
) {
  return direction === "reverse"
    ? "Reverse"
    : "Forward";
}

function formatOpponentStyle(style: string) {
  if (style === "user") {
    return "YOU";
  }

  return style
    .split("_")
    .filter(Boolean)
    .map(
      (part) =>
        `${part[0]?.toUpperCase() ?? ""}${part.slice(1)}`,
    )
    .join(" ");
}

function formatPositionCounts(
  counts: Record<string, number>,
) {
  const entries = Object.entries(counts);

  if (entries.length === 0) {
    return "No players";
  }

  return entries
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([position, count]) => `${position} ${count}`)
    .join(" / ");
}

function formatSignedNumber(value: number) {
  const prefix = value > 0 ? "+" : "";

  return `${prefix}${value.toFixed(2)}`;
}

function readStoredSimulationId() {
  if (typeof window === "undefined") {
    return null;
  }

  const savedValue = window.localStorage.getItem(
    ACTIVE_SIMULATION_STORAGE_KEY,
  );
  const simulationId = Number(savedValue);

  return Number.isInteger(simulationId) &&
    simulationId > 0
    ? simulationId
    : null;
}

function writeStoredSimulationId(
  simulationId: number,
) {
  window.localStorage.setItem(
    ACTIVE_SIMULATION_STORAGE_KEY,
    String(simulationId),
  );
}

function clearStoredSimulation() {
  window.localStorage.removeItem(
    ACTIVE_SIMULATION_STORAGE_KEY,
  );
}

function clampInteger(
  value: number,
  min: number,
  max: number,
) {
  if (!Number.isFinite(value)) {
    return min;
  }

  return Math.min(
    max,
    Math.max(
      min,
      Math.trunc(value),
    ),
  );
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

  return "Draft simulator request failed.";
}

function buildSimulationDraftAIRequest(
  simulation: DraftSimulationState,
  recommendation: DraftRecommendationResponse,
): AIDraftAnalysisRequest | null {
  if (!simulation.current_turn?.is_user_turn) {
    return null;
  }

  const candidatePlayers = [
    recommendation.recommended_player,
    ...recommendation.alternatives.slice(0, 4),
  ];

  return {
    league_id: simulation.league_id,
    is_user_turn:
      simulation.current_turn.is_user_turn,
    season: recommendation.season,
    week: 1,
    scoring_format:
      recommendation.scoring_format,
    candidate_player_ids: candidatePlayers.map(
      (player) => player.player_id,
    ),
    algorithm_recommendation: {
      recommended_player:
        compactDraftPlayer(
          recommendation.recommended_player,
        ),
      alternatives: recommendation.alternatives
        .slice(0, 4)
        .map(compactDraftPlayer),
      recommendation_type:
        recommendation.recommendation_type,
      score_breakdown:
        recommendation.score_breakdown,
      reason_points:
        recommendation.reason_points,
      next_best_comparison:
        recommendation.next_best_comparison,
    },
    team_context: {
      ...recommendation.team_context,
      position_needs:
        recommendation.position_needs,
      league_format: {
        team_count:
          simulation.league.team_count,
        scoring_format:
          simulation.league.scoring_format,
        qb_slots: simulation.league.qb_slots,
        rb_slots: simulation.league.rb_slots,
        wr_slots: simulation.league.wr_slots,
        te_slots: simulation.league.te_slots,
        flex_slots:
          simulation.league.flex_slots,
        superflex_slots:
          simulation.league.superflex_slots,
        dst_slots: simulation.league.dst_slots,
        bench_slots:
          simulation.league.bench_slots,
      },
    },
  };
}

function resolveFinalDraftDecision(
  recommendation: DraftRecommendationResponse,
  aiAnalysis: AIAdvisorResponse | null,
) {
  if (
    recommendation.recommendation_source ===
      "ai_override" &&
    recommendation.final_recommended_player
  ) {
    return {
      player:
        recommendation.final_recommended_player,
      source: "ai_override" as const,
    };
  }

  const aiPlayerId =
    aiAnalysis?.result.recommended_player_id;

  if (
    aiAnalysis?.result
      .agreement_with_algorithm ===
      "disagree" &&
    aiAnalysis.result.confidence >=
      AI_OVERRIDE_CONFIDENCE_THRESHOLD &&
    aiPlayerId
  ) {
    const candidate = [
      recommendation.recommended_player,
      ...recommendation.alternatives,
      ...recommendation.best_available,
    ].find(
      (player) =>
        player.player_id === aiPlayerId,
    );

    if (candidate) {
      return {
        player: candidate,
        source: "ai_override" as const,
      };
    }
  }

  return {
    player: recommendation.recommended_player,
    source: "algorithm" as const,
  };
}

function buildPlayerScoreBreakdown(
  player: DraftBoardPlayer,
) {
  return {
    player_value: player.base_draft_value,
    roster_need_bonus:
      player.roster_need_bonus,
    positional_scarcity_bonus:
      player.positional_scarcity_bonus,
    round_strategy_adjustment:
      player.round_strategy_adjustment,
    positional_overload_penalty:
      player.positional_overload_penalty,
    final_draft_score: player.draft_score,
  };
}

function compactDraftPlayer(
  player: DraftBoardPlayer,
) {
  return {
    player_id: player.player_id,
    display_name: player.display_name,
    position: player.position,
    team: player.team,
    bye_week: player.bye_week,
    fantasy_points_per_game:
      player.fantasy_points_per_game,
    projection: {
      projected_ppg: player.projected_ppg,
      available: player.projection_available,
      source: player.projection_source,
      overall_rank: player.overall_rank,
      position_rank: player.position_rank,
      tier: player.tier,
      adp: player.adp,
      adp_difference: player.adp_difference,
      value_source: player.value_source,
    },
    historical: {
      historical_ppg: player.historical_ppg,
      previous_season_ppg:
        player.previous_season_ppg,
    },
    value_over_replacement:
      player.value_over_replacement,
    base_draft_value:
      player.base_draft_value,
    roster_need_bonus:
      player.roster_need_bonus,
    positional_scarcity_bonus:
      player.positional_scarcity_bonus,
    positional_overload_penalty:
      player.positional_overload_penalty,
    round_strategy_adjustment:
      player.round_strategy_adjustment,
    draft_score: player.draft_score,
  };
}

function isAbortError(error: unknown) {
  return (
    error instanceof DOMException &&
    error.name === "AbortError"
  );
}
