"use client";

import {
  AlertCircle,
  Check,
  ClipboardList,
  GripVertical,
  LoaderCircle,
  Play,
  RotateCcw,
  Search,
  Trash2,
  Undo2,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AIAnalysisCard } from "@/components/ai-analysis-card";
import { ByeWeekBadge } from "@/components/bye-week-badge";
import PlayerAvatar from "@/components/player-avatar";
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
  createDraftSession,
  deleteDraftSession,
  getDraftSession,
  listDraftSessions,
  recordDraftPick,
  resetDraftSession,
  undoLatestDraftPick,
} from "@/lib/draft-assistant-api";
import {
  fetchFantasyTeam,
  fetchMyLeagueTeam,
  getFantasyLeague,
  getLeagueDraftState,
  getTeamAnalytics,
  listLeagueMembers,
  deleteLeagueDraftRoom,
  startLeagueDraftCountdown,
  updateLeagueDraftOrder,
} from "@/lib/fantasy-team-api";
import type {
  DraftBoardPlayer,
  DraftPickResponse,
  DraftRecommendationResponse,
  DraftSessionCreate,
  DraftSessionDetailResponse,
  DraftSessionSummary,
  ScoringFormat,
  SupportedDraftPosition,
} from "@/types/draft-assistant";
import type {
  AIAdvisorResponse,
  AIDraftAnalysisRequest,
} from "@/types/ai-advisor";
import type {
  FantasyDraftType,
  FantasyLeague,
  LeagueMember,
  LeagueSettings,
  TeamAnalytics,
} from "@/types/fantasy-team";

const CURRENT_TEAM_STORAGE_KEY =
  "fantasy-iq-current-team-id";
const DRAFT_DEFAULT_SETTINGS_STORAGE_KEY =
  "fantasy-iq-draft-default-settings";
const DRAFT_ANALYSIS_SEASON = 2026;
const AI_OVERRIDE_CONFIDENCE_THRESHOLD = 0.65;
const MULTIPLAYER_POLL_INTERVAL_MS = 2500;
const POSITIONS = [
  "QB",
  "RB",
  "WR",
  "TE",
  "DST",
  "K",
] as const;

type ViewMode = "entry" | "setup" | "live";
type LeagueSetupMode = "existing" | "manual";
type PositionFilter =
  | "ALL"
  | SupportedDraftPosition;

type SetupForm = {
  leagueMode: LeagueSetupMode;
  selectedLeagueId: number | null;
  leagueName: string;
  userTeamName: string;
  teamCount: number;
  roundCount: number;
  scoringFormat: ScoringFormat;
  draftPosition: number;
  draftType: FantasyDraftType;
  leagueSettings: LeagueSettings;
  useExistingTeam: boolean;
  existingTeamId: number | null;
};

type DraftSetupContext = {
  league: FantasyLeague | null;
  settings: LeagueSettings & {
    name: string;
    season: number;
  };
  fantasyTeamId: number | null;
  teamName: string;
};

const DEFAULT_LEAGUE_SETTINGS: LeagueSettings = {
  scoring_format: "ppr",
  reception_points: 1,
  passing_yards_per_point: 25,
  passing_td_points: 4,
  interception_points: -2,
  rushing_yards_per_point: 10,
  rushing_td_points: 6,
  receiving_yards_per_point: 10,
  receiving_td_points: 6,
  team_count: 12,
  qb_slots: 1,
  rb_slots: 2,
  wr_slots: 2,
  te_slots: 1,
  flex_slots: 1,
  superflex_slots: 0,
  dst_slots: 1,
  bench_slots: 7,
  ir_slots: 0,
  draft_type: "snake",
  draft_rounds: 15,
  draft_status: "unscheduled",
  draft_scheduled_at: null,
  draft_pick_seconds: 90,
  draft_order_type: "draft_position",
  draft_order_locked: false,
  draft_autostart: false,
  draft_room_note: null,
  use_faab: false,
  faab_budget: null,
  waiver_rule: "game_time",
  waiver_priority_rule: "rolling",
  waiver_clear_day: "wednesday",
  waiver_clear_time: "03:00",
  dropped_player_waiver_days: 2,
  allow_zero_faab_bids: true,
  trade_review_hours: 48,
  trade_deadline_week: 12,
  playoff_team_count: null,
  playoff_start_week: null,
  commissioner_note: null,
};

const DEFAULT_SETUP: SetupForm = {
  leagueMode: "existing",
  selectedLeagueId: null,
  leagueName: "Home League",
  userTeamName: "My Draft Team",
  teamCount: 12,
  roundCount: 15,
  scoringFormat: "ppr",
  draftPosition: 1,
  draftType: "snake",
  leagueSettings: DEFAULT_LEAGUE_SETTINGS,
  useExistingTeam: false,
  existingTeamId: null,
};

export default function DraftAssistantPage() {
  return <DraftAssistantExperience />;
}

export function DraftAssistantExperience({
  embeddedLeague,
  initialDraftSessionId,
  redirectToDraftRoom = false,
  hideHeader = false,
  hasPremiumAccess = true,
}: {
  embeddedLeague?: FantasyLeague;
  initialDraftSessionId?: number;
  redirectToDraftRoom?: boolean;
  hideHeader?: boolean;
  hasPremiumAccess?: boolean;
}) {
  const router = useRouter();
  const [mode, setMode] =
    useState<ViewMode>("entry");
  const [sessions, setSessions] = useState<
    DraftSessionSummary[]
  >([]);
  const [leagues, setLeagues] = useState<
    FantasyLeague[]
  >([]);
  const [activeLeague, setActiveLeague] =
    useState<FantasyLeague | null>(null);
  const [teamAnalytics, setTeamAnalytics] =
    useState<TeamAnalytics | null>(null);
  const [detail, setDetail] =
    useState<DraftSessionDetailResponse | null>(
      null,
    );
  const detailRef =
    useRef<DraftSessionDetailResponse | null>(null);
  const [setup, setSetup] =
    useState<SetupForm>(() => ({
      ...DEFAULT_SETUP,
      ...readDraftDefaultSetup(),
      selectedLeagueId:
        embeddedLeague?.id ?? readInitialLeagueId(),
      existingTeamId: readCurrentTeamId(),
    }));
  const [positionFilter, setPositionFilter] =
    useState<PositionFilter>("ALL");
  const [isLoading, setIsLoading] =
    useState(false);
  const [
    pendingPickPlayerId,
    setPendingPickPlayerId,
  ] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] =
    useState("");
  const [draftAiAnalysis, setDraftAiAnalysis] =
    useState<AIAdvisorResponse | null>(null);
  const [
    draftAiAnalysisKey,
    setDraftAiAnalysisKey,
  ] = useState<string | null>(null);
  const [isDraftAiLoading, setIsDraftAiLoading] =
    useState(false);
  const [draftAiMessage, setDraftAiMessage] =
    useState("");

  const draftAiRequestKey = useMemo(
    () => buildDraftAIRequestKey(detail),
    // Only the pick identity should trigger a new AI request key.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [
      detail?.session.id,
      detail?.pick_state.overall_pick,
      detail?.pick_state.is_user_turn,
      detail?.recommendation?.recommended_player
        .player_id,
    ],
  );
  const draftAiRequest =
    useMemo(
      () =>
        detail?.recommendation &&
        detail.pick_state.is_user_turn &&
        draftAiRequestKey
          ? buildDraftAIRequest(
              detail,
              activeLeague,
            )
          : null,
      // The request should only be rebuilt when the pick identity changes.
      // Polling refreshes replace `detail` for the same pick and should not
      // restart AI analysis.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      [draftAiRequestKey, activeLeague?.id],
    );

  useEffect(() => {
    if (
      mode !== "live" ||
      !detail?.recommendation
    ) {
      return;
    }

    if (!detail.pick_state.is_user_turn) {
      return;
    }

    if (detail.recommendation.ai_analysis) {
      return;
    }

    if (!draftAiRequest || !draftAiRequestKey) {
      return;
    }

    if (
      draftAiAnalysisKey === draftAiRequestKey &&
      draftAiAnalysis
    ) {
      return;
    }

    const controller = new AbortController();
    const activeDraftAiRequest =
      draftAiRequest;
    const activeDraftAiRequestKey =
      draftAiRequestKey;

    async function loadDraftAI() {
      if (
        draftAiAnalysisKey !==
        activeDraftAiRequestKey
      ) {
        setDraftAiAnalysis(null);
      }
      setIsDraftAiLoading(true);
      setDraftAiMessage("");

      try {
        const status = await getAIAdvisorStatus(
          controller.signal,
        );

        if (status.status === "unavailable") {
          setDraftAiAnalysis(null);
          setDraftAiAnalysisKey(
            activeDraftAiRequestKey,
          );
          setDraftAiMessage(
            "AI context unavailable. Deterministic recommendation still active.",
          );
          return;
        }

        const analysis =
          await requestDraftAIAnalysis(
            activeDraftAiRequest,
            controller.signal,
          );
        setDraftAiAnalysis(analysis);
        setDraftAiAnalysisKey(
          activeDraftAiRequestKey,
        );
      } catch (error) {
        if (isAbortError(error)) {
          return;
        }
        console.error(error);
        setDraftAiAnalysis(null);
        setDraftAiAnalysisKey(
          activeDraftAiRequestKey,
        );
        setDraftAiMessage(
          "AI context unavailable. Deterministic recommendation still active.",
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
    // Polling can replace `detail.recommendation` for the same pick; the key
    // above is the intentional trigger for starting fresh AI work.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    mode,
    detail?.recommendation?.ai_analysis,
    detail?.pick_state.is_user_turn,
    draftAiRequest,
    draftAiRequestKey,
    draftAiAnalysis,
    draftAiAnalysisKey,
  ]);

  useEffect(() => {
    if (
      mode !== "live" ||
      !detail?.session.current_pick_started_at ||
      detail.session.status !== "in_progress" ||
      activeLeague?.draft_status !== "live"
    ) {
      return;
    }

    const expiresAt =
      new Date(
        detail.session.current_pick_started_at,
      ).getTime() +
      (activeLeague.draft_pick_seconds ??
        detail.session.draft_pick_seconds) *
        1000;
    const timeout = window.setTimeout(() => {
      void getDraftSession(detail.session.id)
        .then((nextDetail) =>
          hydrateLiveDetail(
            nextDetail,
            activeLeague,
          ),
        )
        .catch((error) => {
          console.error(error);
        });
    }, Math.max(expiresAt - Date.now(), 0) + 25);

    return () => {
      window.clearTimeout(timeout);
    };
    // hydrateLiveDetail is stable for the current render and intentionally
    // omitted to avoid replacing the deadline timer on unrelated updates.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    mode,
    detail?.session.id,
    detail?.session.current_pick_started_at,
    detail?.session.status,
    activeLeague?.draft_status,
    activeLeague?.draft_pick_seconds,
  ]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      if (embeddedLeague) {
        setLeagues([embeddedLeague]);
        setActiveLeague(embeddedLeague);
        setSetup((currentSetup) =>
          applyLeagueToSetup(
            {
              ...currentSetup,
              leagueMode: "existing",
              selectedLeagueId: embeddedLeague.id,
            },
            embeddedLeague,
          ),
        );
        if (initialDraftSessionId) {
          void loadSession(initialDraftSessionId);
          return;
        }
        void loadEmbeddedLeagueDraft(
          embeddedLeague.id,
          controller.signal,
        );
        return;
      }

      const initialSessionId =
        initialDraftSessionId ??
        readInitialSessionId();

      if (initialSessionId !== null) {
        void loadSession(initialSessionId);
      }
      void refreshSessions(controller.signal);
      void refreshLeagues(controller.signal);
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [embeddedLeague?.id, initialDraftSessionId]);

  useEffect(() => {
    if (
      !embeddedLeague ||
      mode !== "live" ||
      !detail?.session.id
    ) {
      return;
    }

    let requestInFlight = false;
    const interval = window.setInterval(() => {
      if (requestInFlight) {
        return;
      }
      requestInFlight = true;
      void getDraftSession(detail.session.id)
        .then((nextDetail) =>
          hydrateLiveDetail(nextDetail),
        )
        .catch((error) => {
          void recoverMissingDraftSession(
            error,
            detail.session.id,
          ).then((recovered) => {
            if (!recovered) {
              console.error(error);
            }
          });
        })
        .finally(() => {
          requestInFlight = false;
        });
    }, MULTIPLAYER_POLL_INTERVAL_MS);

    return () => {
      window.clearInterval(interval);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    embeddedLeague?.id,
    mode,
    detail?.session.id,
    activeLeague?.id,
  ]);

  async function loadEmbeddedLeagueDraft(
    leagueId: number,
    signal?: AbortSignal,
  ) {
    setIsLoading(true);
    setErrorMessage("");

    try {
      const state = await getLeagueDraftState(
        leagueId,
        signal,
      );

      if (state.draft_session_id) {
        if (
          redirectToDraftRoom &&
          state.enter_url &&
          !initialDraftSessionId
        ) {
          router.replace(state.enter_url);
          return;
        }

        await loadSession(state.draft_session_id);
        return;
      }

      setMode("setup");
    } catch (error) {
      if (isAbortError(error)) {
        return;
      }

      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
      setMode("setup");
    } finally {
      setIsLoading(false);
    }
  }

  async function refreshSessions(
    signal?: AbortSignal,
  ) {
    setIsLoading(true);
    setErrorMessage("");

    try {
      const response = await listDraftSessions(
        signal,
      );
      setSessions(response.sessions);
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

  async function refreshLeagues(
    _signal?: AbortSignal,
  ) {
    void _signal;
    try {
      const selectableLeagues =
        embeddedLeague !== undefined
          ? [embeddedLeague]
          : [];
      setLeagues(selectableLeagues);

      if (selectableLeagues.length === 0) {
        setSetup((currentSetup) => ({
          ...currentSetup,
          leagueMode: "manual",
          selectedLeagueId: null,
        }));
        return;
      }

      setSetup((currentSetup) => {
        if (currentSetup.selectedLeagueId) {
          const selectedLeague = selectableLeagues.find(
            (league) =>
              league.id ===
              currentSetup.selectedLeagueId,
          );

          return selectedLeague
            ? applyLeagueToSetup(
                currentSetup,
                selectedLeague,
              )
            : currentSetup;
        }

        return applyLeagueToSetup(
          currentSetup,
          selectableLeagues[0],
        );
      });
    } catch (error) {
      if (isAbortError(error)) {
        return;
      }
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    }
  }

  async function startDraft() {
    setIsLoading(true);
    setErrorMessage("");

    try {
      const draftContext =
        await resolveDraftSetupContext(setup);

      if (
        draftContext.league &&
        isNativeLeague(draftContext.league)
      ) {
        const launchedDraft =
          await startLeagueDraftCountdown(
            draftContext.league.id,
          );
        router.push(launchedDraft.enter_url);
        return;
      }

      const payload: DraftSessionCreate = {
        league_name: draftContext.settings.name,
        user_team_name:
          draftContext.teamName,
        name: `${draftContext.settings.name} Draft`,
        season: DRAFT_ANALYSIS_SEASON,
        scoring_format:
          draftContext.settings.scoring_format,
        team_count:
          draftContext.settings.team_count,
        round_count:
          draftContext.settings.draft_rounds,
        draft_position: setup.draftPosition,
        draft_type:
          draftContext.settings.draft_type,
        qb_slots: draftContext.settings.qb_slots,
        rb_slots: draftContext.settings.rb_slots,
        wr_slots: draftContext.settings.wr_slots,
        te_slots: draftContext.settings.te_slots,
        flex_slots: draftContext.settings.flex_slots,
        superflex_slots:
          draftContext.settings.superflex_slots,
        dst_slots: draftContext.settings.dst_slots,
        bench_slots:
          draftContext.settings.bench_slots,
        ir_slots: draftContext.settings.ir_slots,
        draft_pick_seconds:
          draftContext.settings.draft_pick_seconds,
        fantasy_team_id:
          draftContext.fantasyTeamId,
        use_existing_fantasy_team:
          draftContext.fantasyTeamId !== null,
      };

      const nextDetail = await createDraftSession(
        payload,
      );

      await hydrateLiveDetail(
        nextDetail,
        draftContext.league ?? undefined,
      );
      setMode("live");
      if (!embeddedLeague) {
        void refreshSessions();
      }
      void refreshLeagues();
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function resolveDraftSetupContext(
    currentSetup: SetupForm,
  ): Promise<DraftSetupContext> {
    if (
      currentSetup.useExistingTeam &&
      currentSetup.existingTeamId
    ) {
      const teamDetail = await fetchFantasyTeam(
        currentSetup.existingTeamId,
      );
      return {
        league: teamDetail.league,
        settings: {
          ...getLeagueSettings(teamDetail.league),
          name: teamDetail.league.name,
          season: teamDetail.league.season,
        },
        fantasyTeamId: teamDetail.team.id,
        teamName: teamDetail.team.name,
      };
    }

    if (currentSetup.leagueMode === "existing") {
      const league = await getSelectedLeague(
        currentSetup,
      );
      const teamDetail = await fetchMyLeagueTeam(
        league.id,
      );

      return {
        league,
        settings: {
          ...getLeagueSettings(league),
          name: league.name,
          season: league.season,
        },
        fantasyTeamId: teamDetail.team.id,
        teamName: teamDetail.team.name,
      };
    }

    return {
      league: null,
      settings: leagueFromSetup(currentSetup),
      fantasyTeamId: null,
      teamName: currentSetup.userTeamName.trim(),
    };
  }

  async function getSelectedLeague(
    currentSetup: SetupForm,
  ) {
    const leagueId =
      currentSetup.selectedLeagueId;

    if (leagueId === null) {
      throw new Error(
        "Select a league or create a manual league.",
      );
    }

    return getFantasyLeague(leagueId);
  }

  async function hydrateLiveDetail(
    nextDetail: DraftSessionDetailResponse,
    knownLeague?: FantasyLeague,
    allowRegression = false,
  ) {
    const currentDetail = detailRef.current;
    if (
      !allowRegression &&
      currentDetail?.session.id ===
        nextDetail.session.id &&
      (nextDetail.session.current_overall_pick <
        currentDetail.session.current_overall_pick ||
        nextDetail.picks.length <
          currentDetail.picks.length)
    ) {
      return;
    }

    detailRef.current = nextDetail;
    setDetail(nextDetail);

    if (
      embeddedLeague &&
      initialDraftSessionId &&
      nextDetail.session.id !== initialDraftSessionId
    ) {
      router.replace(
        `/leagues/${embeddedLeague.id}/draft/${nextDetail.session.id}`,
      );
    }

    const league =
      knownLeague ??
      (nextDetail.session.league_id
        ? await getFantasyLeague(
            nextDetail.session.league_id,
          )
        : null);

    setActiveLeague(league);

    void refreshTeamAnalytics(nextDetail);
  }

  async function refreshTeamAnalytics(
    nextDetail: DraftSessionDetailResponse,
  ) {
    if (nextDetail.session.fantasy_team_id) {
      try {
        const analytics = await getTeamAnalytics(
          nextDetail.session.fantasy_team_id,
        );
        setTeamAnalytics(analytics);
      } catch (error) {
        console.error(error);
        setTeamAnalytics(null);
      }
    } else {
      setTeamAnalytics(null);
    }
  }

  async function loadSession(sessionId: number) {
    setIsLoading(true);
    setErrorMessage("");

    try {
      const nextDetail = await getDraftSession(
        sessionId,
      );
      await hydrateLiveDetail(nextDetail);
      setMode("live");
    } catch (error) {
      if (
        await recoverMissingDraftSession(
          error,
          sessionId,
        )
      ) {
        return;
      }

      if (!isDraftSessionNotFoundError(error)) {
        console.error(error);
      }
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function recoverMissingDraftSession(
    error: unknown,
    missingSessionId: number,
  ) {
    if (
      !embeddedLeague ||
      !isDraftSessionNotFoundError(error)
    ) {
      return false;
    }

    try {
      const state = await getLeagueDraftState(
        embeddedLeague.id,
      );

      if (
        state.draft_session_id &&
        state.enter_url &&
        state.draft_session_id !== missingSessionId
      ) {
        router.replace(state.enter_url);
        return true;
      }

      setDetail(null);
      setMode("setup");
      setErrorMessage(
        state.draft_session_id
          ? "This draft room could not be loaded. Start a fresh draft room."
          : "",
      );
      return true;
    } catch (recoveryError) {
      console.error(recoveryError);
      return false;
    }
  }

  async function recordPick(
    player: DraftBoardPlayer,
    isUserPick: boolean,
  ) {
    if (!detail || pendingPickPlayerId) {
      return;
    }

    if (
      activeLeague &&
      isNativeLeague(activeLeague) &&
      activeLeague.draft_status !== "live"
    ) {
      setErrorMessage(
        "Drafting unlocks when the countdown reaches zero.",
      );
      return;
    }

    setPendingPickPlayerId(player.player_id);
    setIsLoading(true);
    setErrorMessage("");

    try {
      const nextDetail = await recordDraftPick(
        detail.session.id,
        player,
        isUserPick,
        false,
      );
      await hydrateLiveDetail(
        preserveLiveBoardAfterFastPick(
          detail,
          nextDetail,
        ),
        activeLeague ?? undefined,
      );
      void refreshSessions();
    } catch (error) {
      try {
        const reconciledDetail = await getDraftSession(
          detail.session.id,
        );
        const pickWasCommitted = reconciledDetail.picks.some(
          (pick) => pick.player_id === player.player_id,
        );
        if (pickWasCommitted) {
          await hydrateLiveDetail(
            preserveLiveBoardAfterFastPick(
              detail,
              reconciledDetail,
            ),
            activeLeague ?? undefined,
          );
          return;
        }
      } catch {
        // Continue through normal recovery when the API is still unavailable.
      }

      if (
        await recoverMissingDraftSession(
          error,
          detail.session.id,
        )
      ) {
        return;
      }

      if (!isDraftSessionNotFoundError(error)) {
        console.error(error);
      }
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
      setPendingPickPlayerId(null);
    }
  }

  async function undoLatestPick() {
    if (!detail) {
      return;
    }

    setIsLoading(true);
    setErrorMessage("");

    try {
      const nextDetail =
        await undoLatestDraftPick(
          detail.session.id,
        );
      await hydrateLiveDetail(
        nextDetail,
        activeLeague ?? undefined,
        true,
      );
      void refreshSessions();
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function resetDraft() {
    if (!detail) {
      return;
    }

    const confirmed = window.confirm(
      "Reset this draft session to pick one?",
    );

    if (!confirmed) {
      return;
    }

    setIsLoading(true);
    setErrorMessage("");

    try {
      const nextDetail =
        await resetDraftSession(
          detail.session.id,
        );
      await hydrateLiveDetail(
        nextDetail,
        activeLeague ?? undefined,
        true,
      );
      void refreshSessions();
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function deleteDraft() {
    if (!detail) {
      return;
    }

    const confirmed = window.confirm(
      "Delete this draft session?",
    );

    if (!confirmed) {
      return;
    }

    setIsLoading(true);
    setErrorMessage("");

    try {
      if (activeLeague && isNativeLeague(activeLeague)) {
        await deleteLeagueDraftRoom(activeLeague.id);
      } else {
        await deleteDraftSession(
          detail.session.id,
        );
      }

      setDetail(null);
      if (embeddedLeague) {
        try {
          const refreshedLeague =
            await getFantasyLeague(embeddedLeague.id);
          setActiveLeague(refreshedLeague);
          setLeagues([refreshedLeague]);
        } catch (refreshError) {
          console.error(refreshError);
          setActiveLeague(embeddedLeague);
        }
      } else {
        setActiveLeague(null);
      }
      setTeamAnalytics(null);
      setMode(embeddedLeague ? "setup" : "entry");
      if (!embeddedLeague) {
        await refreshSessions();
      }
    } catch (error) {
      console.error(error);
      setErrorMessage(
        getReadableErrorMessage(error),
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <section className="mx-auto max-w-[104rem]">
      {!hideHeader && (
        <PageHeader
          eyebrow="Draft Room"
          title="Draft Assistant"
          description="Track every pick, find players quickly, and get a simple recommendation when it is your turn."
        />
      )}

      {errorMessage && (
        <ErrorBanner message={errorMessage} />
      )}

      {mode === "entry" && (
        <EntryFlow
          sessions={sessions}
          isLoading={isLoading}
          onStartNew={() => setMode("setup")}
          onContinue={loadSession}
        />
      )}

      {mode === "setup" && (
        <SetupWizard
          setup={setup}
          leagues={leagues}
          isLoading={isLoading}
          externalOnly={!embeddedLeague}
          onSetupChange={setSetup}
          onCancel={() =>
            setMode(embeddedLeague ? "setup" : "entry")
          }
          onStartDraft={startDraft}
        />
      )}

      {mode === "live" && detail && (
        <LiveDraft
          detail={detail}
          league={activeLeague}
          teamAnalytics={teamAnalytics}
          draftAiAnalysis={draftAiAnalysis}
          draftAiAnalysisKey={draftAiAnalysisKey}
          draftAiRequestKey={draftAiRequestKey}
          isDraftAiLoading={isDraftAiLoading}
          draftAiMessage={draftAiMessage}
          positionFilter={positionFilter}
          isLoading={isLoading}
          pendingPickPlayerId={pendingPickPlayerId}
          hasPremiumAccess={hasPremiumAccess}
          showDraftMenu={!embeddedLeague}
          onPositionFilterChange={
            setPositionFilter
          }
          onRecordPick={recordPick}
          onUndoLatestPick={undoLatestPick}
          onResetDraft={resetDraft}
          onDeleteDraft={deleteDraft}
          onBackToEntry={() =>
            setMode(embeddedLeague ? "setup" : "entry")
          }
        />
      )}
    </section>
  );
}

function EntryFlow({
  sessions,
  isLoading,
  onStartNew,
  onContinue,
}: {
  sessions: DraftSessionSummary[];
  isLoading: boolean;
  onStartNew: () => void;
  onContinue: (sessionId: number) => void;
}) {
  return (
    <div className="mt-6 grid gap-5 lg:grid-cols-[0.85fr_1.15fr]">
      <div className="rounded-lg bg-neutral-900 p-6 text-white shadow-sm">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-red-700 p-2">
            <Play size={20} />
          </div>
          <div>
            <h2 className="text-2xl font-black">
              Start New Draft
            </h2>
            <p className="text-sm font-semibold text-neutral-400">
              Create a saved live draft room.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onStartNew}
          className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-4 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
        >
          <ClipboardList size={18} />
          Start New Draft
        </button>
      </div>

      {sessions.length > 0 && (
        <div className="surface overflow-hidden">
          <div className="border-b border-neutral-100 px-5 py-5">
            <h2 className="text-2xl font-black text-neutral-950">
              Continue Draft
            </h2>
            <p className="mt-1 text-sm font-semibold text-neutral-500">
              Resume an unfinished saved session.
            </p>
          </div>

          <div className="divide-y divide-neutral-100">
            {sessions.map((session) => (
              <button
                key={session.id}
                type="button"
                onClick={() =>
                  onContinue(session.id)
                }
                disabled={isLoading}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition hover:bg-neutral-50 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <div>
                  <p className="font-black text-neutral-950">
                    {session.name}
                  </p>
                  <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                    Pick{" "}
                    {session.current_overall_pick} /{" "}
                    {session.team_count} teams /{" "}
                    {session.round_count} rounds
                  </p>
                </div>
                <span className="rounded-lg bg-neutral-900 px-3 py-2 text-xs font-black uppercase tracking-wide text-white">
                  Continue
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function SetupWizard({
  setup,
  leagues,
  isLoading,
  externalOnly,
  onSetupChange,
  onCancel,
  onStartDraft,
}: {
  setup: SetupForm;
  leagues: FantasyLeague[];
  isLoading: boolean;
  externalOnly: boolean;
  onSetupChange: (setup: SetupForm) => void;
  onCancel: () => void;
  onStartDraft: () => void;
}) {
  const canUseExistingTeam =
    !externalOnly && setup.existingTeamId !== null;
  const selectedLeague =
    leagues.find(
      (league) =>
        league.id === setup.selectedLeagueId,
    ) ?? null;
  const [draftOrderMembers, setDraftOrderMembers] =
    useState<LeagueMember[]>([]);
  const [
    isDraftOrderSaving,
    setIsDraftOrderSaving,
  ] = useState(false);
  const [draftOrderError, setDraftOrderError] =
    useState("");
  const selectedLeagueId =
    selectedLeague?.id ?? null;
  const canManageDraftOrder =
    Boolean(
      selectedLeague &&
        selectedLeague.current_user_role ===
          "commissioner" &&
        !selectedLeague.draft_order_locked &&
        selectedLeague.draft_status !== "live" &&
        selectedLeague.draft_status !== "complete",
    );
  const startDraftLabel =
    selectedLeague && isNativeLeague(selectedLeague)
      ? "Start 1-Minute Countdown"
      : "Start Draft";

  useEffect(() => {
    if (externalOnly || !selectedLeagueId) {
      return;
    }

    const controller = new AbortController();

    void listLeagueMembers(
      selectedLeagueId,
      controller.signal,
    )
      .then(setDraftOrderMembers)
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          console.error(error);
        }
      });

    return () => {
      controller.abort();
    };
  }, [externalOnly, selectedLeagueId]);

  async function saveDraftOrder(
    nextMembers: LeagueMember[],
  ) {
    if (!selectedLeague || !canManageDraftOrder) {
      return;
    }

    setIsDraftOrderSaving(true);
    setDraftOrderError("");

    try {
      const teamMembers = nextMembers.filter(
        (member) => member.team_id !== null,
      );
      const orderedTeams = nextMembers
        .filter(
          (member) =>
            member.team_id !== null &&
            member.draft_position !== null,
        )
        .map((member) => ({
          team_id: member.team_id as number,
          draft_position:
            member.draft_position as number,
        }));

      if (orderedTeams.length !== teamMembers.length) {
        setDraftOrderError(
          "Every team needs a draft spot before saving the order.",
        );
        return;
      }

      const updatedMembers =
        await updateLeagueDraftOrder(
          selectedLeague.id,
          {
            teams: orderedTeams,
          },
        );
      setDraftOrderMembers(updatedMembers);
    } catch (error) {
      console.error(error);
      setDraftOrderError(
        getReadableErrorMessage(
          error,
          "Draft order could not be saved.",
        ),
      );
    } finally {
      setIsDraftOrderSaving(false);
    }
  }

  function update(values: Partial<SetupForm>) {
    const nextSetup = {
      ...setup,
      ...values,
    };

    if (
      nextSetup.draftPosition >
      nextSetup.teamCount
    ) {
      nextSetup.draftPosition =
        nextSetup.teamCount;
    }

    onSetupChange(nextSetup);
  }

  function updateLeagueSettings(
    values: Partial<LeagueSettings>,
  ) {
    const nextSettings = {
      ...setup.leagueSettings,
      ...values,
    };

    update({
      leagueSettings: nextSettings,
      teamCount: nextSettings.team_count,
      roundCount: nextSettings.draft_rounds,
      scoringFormat: nextSettings.scoring_format,
      draftType: nextSettings.draft_type,
    });
  }

  return (
    <div className="surface mt-6 p-5">
      {!externalOnly && (
        <div className="rounded-lg border border-red-100 bg-red-50 p-4">
          <p className="text-sm font-black uppercase tracking-wide text-red-700">
            Native League Draft
          </p>
          <h2 className="mt-1 text-xl font-black text-neutral-950">
            This draft uses the league dashboard settings
          </h2>
          <p className="mt-2 text-sm font-semibold leading-6 text-neutral-600">
            Team count, roster rules, draft order, clock, and commissioner controls come from this Fantasy IQ league.
          </p>
        </div>
      )}

      {externalOnly && (
        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
          <p className="text-sm font-black uppercase tracking-wide text-red-700">
            External Draft Tracker
          </p>
          <h2 className="mt-1 text-xl font-black text-neutral-950">
            Run a draft without creating a Fantasy IQ league
          </h2>
          <p className="mt-2 text-sm font-semibold leading-6 text-neutral-500">
            These settings are only for tracking an outside league and getting draft help.
          </p>
        </div>
      )}

      {setup.leagueMode === "existing" &&
        leagues.length > 0 && (
          <div className="mt-5">
            <SettingSelect
              label="League"
              value={
                setup.selectedLeagueId?.toString() ??
                ""
              }
              onChange={(value) => {
                const league = leagues.find(
                  (item) =>
                    item.id === Number(value),
                );
                if (league) {
                  onSetupChange(
                    applyLeagueToSetup(
                      setup,
                      league,
                    ),
                  );
                }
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
          </div>
        )}

      {!externalOnly && selectedLeague && (
        <LeagueDraftOrderPreview
          league={selectedLeague}
          members={draftOrderMembers}
          canManageDraftOrder={canManageDraftOrder}
          isSaving={isDraftOrderSaving}
          errorMessage={draftOrderError}
          onOrderChange={saveDraftOrder}
        />
      )}

      <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {setup.leagueMode === "manual" && (
          <TextInput
            label="League name"
            value={setup.leagueName}
            onChange={(value) =>
              update({ leagueName: value })
            }
          />
        )}
        <TextInput
          label="User team name"
          value={setup.userTeamName}
          onChange={(value) =>
            update({ userTeamName: value })
          }
        />
        {externalOnly && (
          <NumberInput
            label="Draft position"
            value={setup.draftPosition}
            min={1}
            max={setup.teamCount}
            onChange={(value) =>
              update({ draftPosition: value })
            }
          />
        )}
      </div>

      {setup.leagueMode === "manual" && (
        <ManualLeagueSettings
          settings={setup.leagueSettings}
          onUpdate={updateLeagueSettings}
        />
      )}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
          <p className="text-sm font-black text-neutral-950">
            Draft format
          </p>
          <p className="mt-2 text-2xl font-black text-red-700">
            {formatDraftType(setup.draftType)}
          </p>
          <p className="mt-1 text-sm font-bold text-neutral-500">
            {setup.roundCount} rounds /{" "}
            {formatScoringFormat(
              setup.scoringFormat,
            )}
          </p>
        </div>

        {!externalOnly && (
          <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
          <p className="text-sm font-black text-neutral-950">
            Fantasy IQ team
          </p>
          <label className="mt-3 flex items-center gap-3 text-sm font-bold text-neutral-700">
            <input
              type="checkbox"
              checked={
                setup.useExistingTeam &&
                canUseExistingTeam
              }
              disabled={!canUseExistingTeam}
              onChange={(event) =>
                update({
                  useExistingTeam:
                    event.target.checked,
                })
              }
            />
            Existing Fantasy IQ team
            {setup.existingTeamId
              ? ` #${setup.existingTeamId}`
              : " unavailable"}
          </label>
          <label className="mt-2 flex items-center gap-3 text-sm font-bold text-neutral-700">
            <input
              type="checkbox"
              checked={!setup.useExistingTeam}
              onChange={(event) =>
                update({
                  useExistingTeam:
                    !event.target.checked,
                })
              }
            />
            New draft-specific team
          </label>
          </div>
        )}
      </div>

      <LeagueSettingsSummary
        league={leagueFromSetup(setup)}
      />

      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={onStartDraft}
          disabled={isLoading}
          className="inline-flex items-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
        >
          {isLoading ? (
            <LoaderCircle
              size={17}
              className="animate-spin"
            />
          ) : (
            <Play size={17} />
          )}
          {startDraftLabel}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}

function LeagueDraftOrderPreview({
  league,
  members,
  canManageDraftOrder,
  isSaving,
  errorMessage,
  onOrderChange,
}: {
  league: FantasyLeague;
  members: LeagueMember[];
  canManageDraftOrder: boolean;
  isSaving: boolean;
  errorMessage: string;
  onOrderChange: (
    members: LeagueMember[],
  ) => Promise<void>;
}) {
  const [draggedTeamId, setDraggedTeamId] =
    useState<number | null>(null);
  const draftSpots = useMemo(
    () =>
      buildDraftOrderSpots({
        league,
        members,
      }),
    [league, members],
  );
  const assignedCount = draftSpots.filter(
    (spot) => spot.member?.team_id,
  ).length;
  const joinedTeamCount = members.filter(
    (member) => member.team_id !== null,
  );
  const joinedTeamTotal = joinedTeamCount.length;
  const isComplete =
    joinedTeamTotal >= 2 &&
    assignedCount === joinedTeamTotal;
  const draftRuleLabel = `${formatDraftOrderType(league.draft_order_type)} / ${formatDraftType(league.draft_type)}`;
  const instruction = canManageDraftOrder
    ? "Drag team cards between draft spots before the draft starts."
    : league.current_user_role === "commissioner"
      ? "Draft order is locked once the draft is live or complete."
      : "Only the commissioner can edit draft order.";

  function moveTeamToSpot(targetSpot: number) {
    if (
      !canManageDraftOrder ||
      isSaving ||
      draggedTeamId === null
    ) {
      return;
    }

    const sourceIndex = draftSpots.findIndex(
      (spot) =>
        spot.member?.team_id === draggedTeamId,
    );
    const targetIndex = draftSpots.findIndex(
      (spot) => spot.spot === targetSpot,
    );

    if (sourceIndex < 0 || targetIndex < 0) {
      setDraggedTeamId(null);
      return;
    }

    const nextSpots = draftSpots.map((spot) => ({
      ...spot,
    }));
    const sourceMember =
      nextSpots[sourceIndex].member;
    nextSpots[sourceIndex].member =
      nextSpots[targetIndex].member;
    nextSpots[targetIndex].member = sourceMember;

    const positionByTeamId = new Map<
      number,
      number
    >();
    nextSpots.forEach((spot) => {
      if (spot.member?.team_id) {
        positionByTeamId.set(
          spot.member.team_id,
          spot.spot,
        );
      }
    });

    const nextMembers = members.map((member) =>
      member.team_id &&
      positionByTeamId.has(member.team_id)
        ? {
            ...member,
            draft_position:
              positionByTeamId.get(
                member.team_id,
              ) ?? null,
          }
        : member,
    );

    setDraggedTeamId(null);
    void onOrderChange(nextMembers);
  }

  return (
    <div className="mt-5 rounded-lg border border-neutral-200 bg-white p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-black uppercase tracking-wide text-red-700">
            Draft Order
          </p>
          <h3 className="mt-1 text-lg font-black text-neutral-950">
            {isComplete
              ? "Ready to lock on start"
              : "Assign every joined team before starting"}
          </h3>
          <p className="mt-1 text-sm font-semibold text-neutral-500">
            {assignedCount}/{joinedTeamTotal} joined teams assigned. League capacity {league.team_count}. {draftRuleLabel}.
          </p>
          <p className="mt-1 text-sm font-semibold text-neutral-500">
            {instruction}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isSaving && (
            <span className="inline-flex items-center gap-2 rounded-lg bg-neutral-100 px-3 py-2 text-xs font-black uppercase tracking-wide text-neutral-700">
              <LoaderCircle
                size={14}
                className="animate-spin"
              />
              Saving
            </span>
          )}
          <span
            className={[
              "rounded-lg px-3 py-2 text-xs font-black uppercase tracking-wide",
              isComplete
                ? "bg-green-50 text-green-700"
                : "bg-red-50 text-red-700",
            ].join(" ")}
          >
            {isComplete ? "Complete" : "Needs setup"}
          </span>
        </div>
      </div>

      {errorMessage && (
        <p className="mt-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">
          {errorMessage}
        </p>
      )}

      <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        {draftSpots.map(({ spot, member }) => {
          const canDrag =
            canManageDraftOrder &&
            !isSaving &&
            member?.team_id !== null &&
            member?.team_id !== undefined;

          return (
            <div
              key={spot}
              draggable={canDrag}
              onDragStart={() => {
                if (canDrag && member?.team_id) {
                  setDraggedTeamId(member.team_id);
                }
              }}
              onDragEnd={() =>
                setDraggedTeamId(null)
              }
              onDragOver={(event) => {
                if (canManageDraftOrder) {
                  event.preventDefault();
                }
              }}
              onDrop={(event) => {
                event.preventDefault();
                moveTeamToSpot(spot);
              }}
              className={[
                "rounded-lg border px-3 py-3 transition",
                draggedTeamId !== null &&
                canManageDraftOrder
                  ? "border-red-200 bg-red-50"
                  : "border-neutral-200 bg-neutral-50",
                canDrag
                  ? "cursor-move hover:border-red-300 hover:bg-white"
                  : "",
              ].join(" ")}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
                    Spot {spot}
                  </p>
                  <p className="mt-1 truncate font-black text-neutral-950">
                    {member?.team_name ?? "Open"}
                  </p>
                  <p className="mt-1 truncate text-xs font-bold uppercase tracking-wide text-neutral-500">
                    {member?.display_name ??
                      "No manager"}
                  </p>
                  <p className="mt-2 text-xs font-black uppercase tracking-wide text-red-700">
                    {member?.team_name
                      ? `${member.team_name} owns ${formatDraftOrderPickExamples(
                          spot,
                          league,
                        )}`
                      : `${formatDraftOrderPickExamples(
                          spot,
                          league,
                        )} unassigned`}
                  </p>
                </div>
                {canDrag && (
                  <GripVertical
                    size={17}
                    className="mt-1 shrink-0 text-neutral-400"
                    aria-hidden="true"
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

type DraftOrderSpot = {
  spot: number;
  member: LeagueMember | null;
};

function buildDraftOrderSpots({
  league,
  members,
}: {
  league: FantasyLeague;
  members: LeagueMember[];
}): DraftOrderSpot[] {
  const teamMembers = members.filter(
    (member) => member.team_id !== null,
  );
  const spotCount = Math.max(
    league.team_count,
    teamMembers.length,
  );
  const spots = Array.from(
    {
      length: spotCount,
    },
    (_, index) => ({
      spot: index + 1,
      member: null as LeagueMember | null,
    }),
  );
  const unassignedMembers: LeagueMember[] = [];

  [...teamMembers]
    .sort(compareDraftOrderMembers)
    .forEach((member) => {
      const draftPosition = member.draft_position;
      const targetSpot =
        draftPosition !== null &&
        draftPosition >= 1 &&
        draftPosition <= spotCount
          ? spots[draftPosition - 1]
          : null;

      if (targetSpot && targetSpot.member === null) {
        targetSpot.member = member;
        return;
      }

      unassignedMembers.push(member);
    });

  unassignedMembers.forEach((member) => {
    const openSpot = spots.find(
      (spot) => spot.member === null,
    );
    if (openSpot) {
      openSpot.member = member;
    }
  });

  return spots;
}

function formatDraftOrderPickExamples(
  draftSpot: number,
  league: FantasyLeague,
) {
  const pickNumbers: number[] = [];

  for (
    let round = 1;
    round <= league.draft_rounds;
    round += 1
  ) {
    const pickInRound =
      league.draft_type === "snake" &&
      round % 2 === 0
        ? league.team_count - draftSpot + 1
        : draftSpot;
    pickNumbers.push(
      (round - 1) * league.team_count +
        pickInRound,
    );
  }

  const preview = pickNumbers
    .slice(0, 3)
    .join(", ");

  return pickNumbers.length > 3
    ? `picks ${preview}...`
    : `picks ${preview}`;
}

function compareDraftOrderMembers(
  first: LeagueMember,
  second: LeagueMember,
) {
  const firstPosition =
    first.draft_position ?? Number.MAX_SAFE_INTEGER;
  const secondPosition =
    second.draft_position ?? Number.MAX_SAFE_INTEGER;

  if (firstPosition !== secondPosition) {
    return firstPosition - secondPosition;
  }

  return (first.team_name ?? first.display_name).localeCompare(
    second.team_name ?? second.display_name,
  );
}

function formatDraftOrderType(
  draftOrderType: FantasyLeague["draft_order_type"],
) {
  if (draftOrderType === "custom") {
    return "Custom order";
  }

  if (draftOrderType === "random") {
    return "Random order";
  }

  return "Joined spots";
}

function ManualLeagueSettings({
  settings,
  onUpdate,
}: {
  settings: LeagueSettings;
  onUpdate: (
    values: Partial<LeagueSettings>,
  ) => void;
}) {
  return (
    <details
      open
      className="mt-5 rounded-lg border border-neutral-200 bg-white p-4"
    >
      <summary className="cursor-pointer text-sm font-black uppercase tracking-wide text-neutral-950">
        Manual league settings
      </summary>
      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <NumberInput
          label="Team count"
          value={settings.team_count}
          min={2}
          max={32}
          onChange={(value) =>
            onUpdate({ team_count: value })
          }
        />
        <NumberInput
          label="Rounds"
          value={settings.draft_rounds}
          min={1}
          max={40}
          onChange={(value) =>
            onUpdate({ draft_rounds: value })
          }
        />
        <SettingSelect
          label="Scoring"
          value={settings.scoring_format}
          onChange={(value) =>
            onUpdate({
              scoring_format:
                value as ScoringFormat,
            })
          }
        >
          <option value="ppr">PPR</option>
          <option value="half_ppr">
            Half PPR
          </option>
          <option value="standard">
            Standard
          </option>
        </SettingSelect>
        <SettingSelect
          label="Draft type"
          value={settings.draft_type}
          onChange={(value) =>
            onUpdate({
              draft_type:
                value as FantasyDraftType,
            })
          }
        >
          <option value="snake">Snake</option>
          <option value="linear">Linear</option>
        </SettingSelect>
        {[
          ["QB slots", "qb_slots", 4],
          ["RB slots", "rb_slots", 6],
          ["WR slots", "wr_slots", 6],
          ["TE slots", "te_slots", 4],
          ["FLEX slots", "flex_slots", 4],
          [
            "SUPERFLEX slots",
            "superflex_slots",
            3,
          ],
          ["DST slots", "dst_slots", 3],
          ["Bench slots", "bench_slots", 20],
          ["IR slots", "ir_slots", 10],
        ].map(([label, key, max]) => (
          <NumberInput
            key={key}
            label={String(label)}
            value={
              Number(
                settings[
                  key as keyof LeagueSettings
                ],
              ) || 0
            }
            min={0}
            max={Number(max)}
            onChange={(value) =>
              onUpdate({
                [key]: value,
              } as Partial<LeagueSettings>)
            }
          />
        ))}
      </div>
    </details>
  );
}

function LeagueSettingsSummary({
  league,
}: {
  league:
    | FantasyLeague
    | (LeagueSettings & {
        name: string;
        season: number;
      });
}) {
  return (
    <div className="mt-5 rounded-lg border border-neutral-200 bg-neutral-50 p-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <StatusMetric
          label="League"
          value={`${league.team_count}-Team ${formatScoringFormat(league.scoring_format)}`}
        />
        <StatusMetric
          label="Roster"
          value={formatRosterSummary(league)}
        />
        <StatusMetric
          label="Draft"
          value={`${formatDraftType(league.draft_type)} / ${league.draft_rounds} rounds`}
        />
      </div>
    </div>
  );
}

function LiveDraft({
  detail,
  league,
  teamAnalytics,
  draftAiAnalysis,
  draftAiAnalysisKey,
  draftAiRequestKey,
  isDraftAiLoading,
  draftAiMessage,
  positionFilter,
  isLoading,
  pendingPickPlayerId,
  hasPremiumAccess,
  showDraftMenu,
  onPositionFilterChange,
  onRecordPick,
  onUndoLatestPick,
  onResetDraft,
  onDeleteDraft,
  onBackToEntry,
}: {
  detail: DraftSessionDetailResponse;
  league: FantasyLeague | null;
  teamAnalytics: TeamAnalytics | null;
  draftAiAnalysis: AIAdvisorResponse | null;
  draftAiAnalysisKey: string | null;
  draftAiRequestKey: string | null;
  isDraftAiLoading: boolean;
  draftAiMessage: string;
  positionFilter: PositionFilter;
  isLoading: boolean;
  pendingPickPlayerId: string | null;
  hasPremiumAccess: boolean;
  showDraftMenu: boolean;
  onPositionFilterChange: (
    value: PositionFilter,
  ) => void;
  onRecordPick: (
    player: DraftBoardPlayer,
    isUserPick: boolean,
  ) => void;
  onUndoLatestPick: () => void;
  onResetDraft: () => void;
  onDeleteDraft: () => void;
  onBackToEntry: () => void;
}) {
  const isUserTurn =
    detail.pick_state.is_user_turn;
  const isNativeLeagueDraft = Boolean(
    league?.provider === "fantasy_iq" &&
      league.commissioner_user_id,
  );
  const isDraftLive =
    !isNativeLeagueDraft ||
    league?.draft_status === "live";
  const isCommissioner =
    league?.current_user_role === "commissioner";
  const canManageDraft =
    !isNativeLeagueDraft || isCommissioner;
  const currentDraftAiAnalysis =
    draftAiRequestKey &&
    draftAiAnalysisKey === draftAiRequestKey
      ? draftAiAnalysis
      : null;
  const visibleDraftAiAnalysis = isUserTurn
    ? detail.recommendation?.ai_analysis ??
      currentDraftAiAnalysis
    : null;
  const visibleIsDraftAiLoading =
    isUserTurn &&
    isDraftAiLoading &&
    !visibleDraftAiAnalysis;
  const visibleDraftAiMessage = isUserTurn
    ? draftAiMessage ||
      "AI context unavailable. Deterministic recommendation still active."
    : "AI draft coach pauses until your pick.";

  const boardPlayers = useMemo(() => {
    const players = detail.board?.players ?? [];

    if (positionFilter === "ALL") {
      return players;
    }

    return players.filter(
      (player) =>
        player.position === positionFilter,
    );
  }, [detail.board?.players, positionFilter]);

  return (
    <div className="mt-6 space-y-5">
      <DraftStatusBar
        detail={detail}
        league={league}
        isLoading={isLoading}
        canManageDraft={canManageDraft}
        onUndoLatestPick={onUndoLatestPick}
        onResetDraft={onResetDraft}
        onDeleteDraft={onDeleteDraft}
        onBackToEntry={onBackToEntry}
        showDraftMenu={showDraftMenu}
      />

      <div className="grid items-start gap-5 2xl:grid-cols-[380px_minmax(0,1fr)]">
        <div className="space-y-5">
          {hasPremiumAccess && (
            <>
              <RecommendationCard
                detail={detail}
                league={league}
                aiAnalysis={visibleDraftAiAnalysis}
                pendingPickPlayerId={
                  pendingPickPlayerId
                }
                isDraftLive={isDraftLive}
                onRecordPick={onRecordPick}
              />
              <AIAnalysisCard
                analysis={visibleDraftAiAnalysis}
                isLoading={visibleIsDraftAiLoading}
                unavailableMessage={visibleDraftAiMessage}
              />
            </>
          )}
          <MyDraftedTeamPanel detail={detail} />
          {detail.pick_state.is_complete &&
            detail.league_team_grades.length > 0 && (
              <LeagueDraftGradesPanel
                detail={detail}
              />
            )}
          {hasPremiumAccess && (
            <LeagueAwareTestDetails
              detail={detail}
              league={league}
              teamAnalytics={teamAnalytics}
            />
          )}
          <DraftHistory picks={detail.picks} />
        </div>

        {hasPremiumAccess ? (
          <PlayerBoard
            players={boardPlayers}
            positionFilter={positionFilter}
            isUserTurn={
              isUserTurn && isDraftLive
            }
            allowOtherTeamPick={!isNativeLeagueDraft}
            pendingPickPlayerId={pendingPickPlayerId}
            onPositionFilterChange={
              onPositionFilterChange
            }
            onRecordPick={onRecordPick}
          />
        ) : (
          <BasicDraftOrderPanel detail={detail} />
        )}
      </div>
    </div>
  );
}

function BasicDraftOrderPanel({
  detail,
}: {
  detail: DraftSessionDetailResponse;
}) {
  const state = detail.pick_state;

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          Draft Order
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          Pick Tracker
        </h2>
        <p className="mt-2 text-sm font-semibold leading-6 text-neutral-600">
          Basic access shows the order and completed picks only.
        </p>
      </div>
      <div className="grid gap-3 p-5 sm:grid-cols-3">
        <StatusMetric
          label="Round"
          value={String(state.current_round)}
        />
        <StatusMetric
          label="Overall"
          value={String(state.overall_pick)}
        />
        <StatusMetric
          label="Team selecting"
          value={formatCurrentTeamLabel(state)}
        />
      </div>
      <DraftHistory picks={detail.picks} />
    </div>
  );
}

function DraftStatusBar({
  detail,
  league,
  isLoading,
  canManageDraft,
  showDraftMenu,
  onUndoLatestPick,
  onResetDraft,
  onDeleteDraft,
  onBackToEntry,
}: {
  detail: DraftSessionDetailResponse;
  league: FantasyLeague | null;
  isLoading: boolean;
  canManageDraft: boolean;
  showDraftMenu: boolean;
  onUndoLatestPick: () => void;
  onResetDraft: () => void;
  onDeleteDraft: () => void;
  onBackToEntry: () => void;
}) {
  const state = detail.pick_state;
  const [now, setNow] = useState(() => Date.now());
  const leagueSummary = league
    ? {
        league: `${league.team_count}-Team ${formatScoringFormat(league.scoring_format)}`,
        roster: formatRosterSummary(league),
        draft: `${formatDraftType(league.draft_type)} / ${league.draft_rounds} rounds`,
      }
    : {
        league: `${detail.session.team_count}-Team ${formatScoringFormat(detail.session.scoring_format)}`,
        roster: "League settings loading",
        draft: `${formatDraftType(detail.session.draft_type)} / ${detail.session.round_count} rounds`,
      };
  const pickClockSeconds =
    league?.draft_pick_seconds ??
    detail.session.draft_pick_seconds ??
    90;
  const isScheduledDraft =
    league?.draft_status === "scheduled" &&
    Boolean(league.draft_scheduled_at);
  const secondsUntilStart =
    isScheduledDraft && league?.draft_scheduled_at
      ? Math.max(
          Math.ceil(
            (new Date(
              league.draft_scheduled_at,
            ).getTime() -
              now) /
              1000,
          ),
          0,
        )
      : null;
  const clockLabel =
    secondsUntilStart !== null
      ? formatClockSeconds(secondsUntilStart)
      : getDraftClockLabel({
          startedAt:
            detail.session.current_pick_started_at,
          pausedRemainingSeconds:
            detail.session.paused_remaining_seconds,
          pickClockSeconds,
          isComplete: state.is_complete,
          now,
        });

  useEffect(() => {
    if (state.is_complete) {
      return;
    }

    const interval = window.setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => {
      window.clearInterval(interval);
    };
  }, [state.is_complete]);

  return (
    <div className="surface p-5">
      <div className="mb-4 grid gap-3 lg:grid-cols-3">
        <StatusMetric
          label="League"
          value={leagueSummary.league}
        />
        <StatusMetric
          label="Roster"
          value={leagueSummary.roster}
        />
        <StatusMetric
          label="Draft"
          value={leagueSummary.draft}
        />
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-8">
        <StatusMetric
          label="Round"
          value={state.current_round.toString()}
        />
        <StatusMetric
          label="Overall pick"
          value={state.overall_pick.toString()}
        />
        <StatusMetric
          label="Team selecting"
          value={formatCurrentTeamLabel(state)}
        />
        <StatusMetric
          label="Your next pick"
          value={
            state.user_next_pick
              ? `Pick ${state.user_next_pick}`
              : "None"
          }
        />
        <StatusMetric
          label="Until your turn"
          value={
            state.selections_until_user_turn ===
            null
              ? "Done"
              : state.selections_until_user_turn.toString()
          }
        />
        <StatusMetric
          label={isScheduledDraft ? "Starts in" : "Clock"}
          value={clockLabel}
          tone={
            state.is_user_turn && !isScheduledDraft
              ? "red"
              : "dark"
          }
        />
        <StatusMetric
          label="On clock"
          value={formatOnClockLabel(state)}
        />
        <StatusMetric
          label="Status"
          value={
            isScheduledDraft
              ? secondsUntilStart === 0
                ? "Draft has begun"
                : "Draft countdown"
              : state.is_user_turn
              ? "Your pick"
              : formatDraftStatus(
                  detail.session.status,
                )
          }
          tone={
            state.is_user_turn && !isScheduledDraft
              ? "red"
              : "dark"
          }
        />
      </div>

      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={onUndoLatestPick}
          disabled={
            !canManageDraft ||
            detail.picks.length === 0 ||
            isLoading
          }
          className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Undo2 size={17} />
          Undo Last Pick
        </button>
        <button
          type="button"
          onClick={onResetDraft}
          disabled={!canManageDraft || isLoading}
          className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RotateCcw size={17} />
          Reset Draft
        </button>
        {showDraftMenu && (
          <button
            type="button"
            onClick={onBackToEntry}
            className="rounded-lg border border-neutral-300 bg-white px-4 py-3 text-sm font-black uppercase tracking-wide text-neutral-700 transition hover:bg-neutral-100"
          >
            Draft Menu
          </button>
        )}
        <button
          type="button"
          onClick={onDeleteDraft}
          disabled={!canManageDraft || isLoading}
          className="ml-auto inline-flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-black uppercase tracking-wide text-red-700 transition hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Trash2 size={17} />
          Delete
        </button>
      </div>
    </div>
  );
}

function RecommendationCard({
  detail,
  league,
  aiAnalysis,
  pendingPickPlayerId,
  isDraftLive,
  onRecordPick,
}: {
  detail: DraftSessionDetailResponse;
  league: FantasyLeague | null;
  aiAnalysis: AIAdvisorResponse | null;
  pendingPickPlayerId: string | null;
  isDraftLive: boolean;
  onRecordPick: (
    player: DraftBoardPlayer,
    isUserPick: boolean,
  ) => void;
}) {
  const recommendation =
    detail.recommendation;

  if (!recommendation) {
    return (
      <div className="surface p-6 text-center font-semibold text-neutral-500">
        No recommendation is available.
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
  const alternativeName =
    comparison.alternative_player_name ??
    "another player";
  const primaryPpgLabel =
    getDraftValueLabel(player);
  const primaryPpg = getPrimaryDraftPpg(player);
  const adpSignal = getAdpSignal(player);
  const leagueFormat = league
    ? `${league.team_count}-Team ${formatScoringFormat(league.scoring_format)}${league.superflex_slots > 0 ? " Superflex" : ""}`
    : `${detail.session.team_count}-Team ${formatScoringFormat(detail.session.scoring_format)}`;
  const isPrimaryPickPending =
    pendingPickPlayerId === player.player_id;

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

        <div className="mt-4">
          <div className="flex min-w-0 items-center gap-4">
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
              <p className="mt-1 text-sm font-black text-white">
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
            onClick={() =>
              onRecordPick(player, true)
            }
            disabled={
              !isDraftLive ||
              !detail.pick_state.is_user_turn ||
              pendingPickPlayerId !== null
            }
            className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-500"
          >
            <Check size={17} />
            {isPrimaryPickPending
              ? "Drafting..."
              : "Draft to My Team"}
          </button>
        </div>

        {finalDecision.source === "ai_override" && (
          <div className="mt-4 rounded-lg border border-red-300/30 bg-red-500/15 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-red-200">
              AI contextual pick
            </p>
            <p className="mt-2 text-sm leading-6 text-neutral-200">
              Contextual analysis favors{" "}
              <span className="font-black">
                {player.display_name}
              </span>
              .
            </p>
            {aiAnalysis && (
              <p className="mt-2 text-xs font-black uppercase tracking-wide text-red-200">
                Confidence{" "}
                {Math.round(
                  aiAnalysis.result.confidence * 100,
                )}
                %
              </p>
            )}
          </div>
        )}

        <div className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
          <ContextPill
            label="Biggest need"
            value={
              teamContext.biggest_need ?? "-"
            }
          />
          <ContextPill
            label="Starter completion"
            value={
              teamContext.starter_completion
            }
          />
          <ContextPill
            label="League format"
            value={leagueFormat}
          />
          <ContextPill
            label="Fantasy IQ Score"
            value={breakdown.final_draft_score.toFixed(
              2,
            )}
          />
          <ContextPill
            label="VOR"
            value={formatSignedDraftNumber(
              player.value_over_replacement,
            )}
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
            label="Overall rank"
            value={formatRank(player.overall_rank)}
          />
          <ContextPill
            label="Market signal"
            value={adpSignal ?? "-"}
          />
        </div>

        <ul className="mt-4 space-y-2 text-sm leading-6 text-neutral-200">
          {recommendation.reason_points
            .slice(0, 4)
            .map((reason) => (
              <li
                key={reason}
                className="flex gap-2"
              >
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-red-300" />
                <span>{reason}</span>
              </li>
            ))}
        </ul>

        {comparison.alternative_player_name && (
          <div className="mt-4 rounded-lg border border-white/10 bg-white/10 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-neutral-400">
              Next-best alternative
            </p>
            <p className="mt-1 font-black">
              {comparison.alternative_player_name}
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
                <h3 className="text-xs font-black uppercase tracking-wide text-neutral-400">
                  Baseline Pick
                </h3>
                <p className="mt-2 text-sm font-black text-white">
                  {algorithmPlayer.display_name}
                </p>
              </div>
            )}
            <div>
              <h3 className="text-xs font-black uppercase tracking-wide text-neutral-400">
                Player Valuation
              </h3>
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
                  label="Replacement level"
                  value={formatDraftNumber(
                    player.replacement_level,
                  )}
                />
                <ContextPill
                  label="VOR"
                  value={formatSignedDraftNumber(
                    player.value_over_replacement,
                  )}
                />
                <ContextPill
                  label="Position rank"
                  value={formatOptionalText(
                    player.position_rank,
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
                  value={formatRank(player.tier)}
                />
                <ContextPill
                  label="ADP"
                  value={formatAdpValue(player)}
                />
              </div>
            </div>

            <div>
              <h3 className="text-xs font-black uppercase tracking-wide text-neutral-400">
                Score Breakdown
              </h3>
              <div className="mt-3 space-y-2 text-sm">
                <ScoreBreakdownRow
                  label="Player Value"
                  value={breakdown.player_value}
                />
                <ScoreBreakdownRow
                  label="Roster Need"
                  value={
                    breakdown.roster_need_bonus
                  }
                  showSign
                />
                <ScoreBreakdownRow
                  label="Positional Scarcity"
                  value={
                    breakdown.positional_scarcity_bonus
                  }
                  showSign
                />
                <ScoreBreakdownRow
                  label="Draft Context"
                  value={
                    breakdown.round_strategy_adjustment
                  }
                  showSign
                />
                <ScoreBreakdownRow
                  label="Overload Penalty"
                  value={
                    -breakdown.positional_overload_penalty
                  }
                  showSign
                />
                <ScoreBreakdownRow
                  label="Final Score"
                  value={
                    breakdown.final_draft_score
                  }
                  strong
                />
              </div>
            </div>

            <div>
              <h3 className="text-xs font-black uppercase tracking-wide text-neutral-400">
                Team Context
              </h3>
              <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
                <ContextPill
                  label="Strongest"
                  value={
                    teamContext.strongest_position ??
                    "-"
                  }
                />
                <ContextPill
                  label="Biggest need"
                  value={
                    teamContext.biggest_need ?? "-"
                  }
                />
                <ContextPill
                  label="Starters"
                  value={
                    teamContext.starter_completion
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
                  value={teamContext.open_starter_slots.toString()}
                />
                <ContextPill
                  label="Estimated team points"
                  value={teamContext.estimated_team_points.toFixed(
                    2,
                  )}
                />
              </div>
              <p className="mt-3 text-xs font-semibold text-neutral-400">
                Expected production uses the backend-selected value source; historical PPG is shown only as context when projections are available.
              </p>
            </div>

            <div>
              <h3 className="text-xs font-black uppercase tracking-wide text-neutral-400">
                Why not {alternativeName}?
              </h3>
              <p className="mt-2 text-sm leading-6 text-neutral-300">
                {comparison.explanation}
              </p>
              <div className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
                <ComparisonPill
                  label={player.display_name}
                  value={comparison.recommended_final_score}
                />
                <ComparisonPill
                  label={alternativeName}
                  value={
                    comparison.alternative_final_score
                  }
                />
              </div>
            </div>
          </div>
        </details>
      </div>

      <div className="border-t border-white/10 p-5">
        <h3 className="text-sm font-black uppercase tracking-wide">
          Top Alternatives
        </h3>
        <div className="mt-3 space-y-2">
          {recommendation.alternatives.map(
            (alternative) => (
              <div
                key={alternative.player_id}
                className="flex items-center justify-between gap-3 rounded-lg bg-white/10 px-3 py-2"
              >
                <div className="min-w-0">
                  <p className="truncate font-black">
                    {alternative.display_name}
                  </p>
                  <p className="text-xs font-bold uppercase tracking-wide text-neutral-400">
                    {alternative.position} /{" "}
                    {alternative.team ??
                      "Free Agent"}{" "}
                    / {getDraftValueShortLabel(
                      alternative,
                    )}{" "}
                    {formatDraftNumber(
                      getPrimaryDraftPpg(
                        alternative,
                      ),
                    )}
                  </p>
                  <div className="mt-1">
                    <ByeWeekBadge
                      byeWeek={alternative.bye_week}
                      showUnavailable
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    onRecordPick(
                      alternative,
                      true,
                    )
                  }
                  disabled={
                    !detail.pick_state.is_user_turn ||
                    pendingPickPlayerId !== null
                  }
                  className="rounded-lg bg-red-700 p-2 text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-500"
                  aria-label={`Draft ${alternative.display_name} to my team`}
                >
                  <Check size={16} />
                </button>
              </div>
            ),
          )}
        </div>
      </div>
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
  return (
    <div
      className={[
        "flex items-center justify-between gap-4 rounded-md px-3 py-2",
        strong
          ? "bg-white text-neutral-950"
          : "bg-white/10 text-white",
      ].join(" ")}
    >
      <span className="font-bold">
        {label}
      </span>
      <span className="font-black tabular-nums">
        {showSign
          ? formatSignedNumber(value)
          : value.toFixed(2)}
      </span>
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
    <div className="rounded-md bg-white/10 px-3 py-2">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-400">
        {label}
      </p>
      <p className="mt-1 font-black text-white">
        {value}
      </p>
    </div>
  );
}

function ComparisonPill({
  label,
  value,
}: {
  label: string;
  value: number | null;
}) {
  return (
    <div className="rounded-md bg-white/10 px-3 py-2">
      <p className="truncate font-bold text-neutral-300">
        {label}
      </p>
      <p className="mt-1 font-black text-white">
        {value === null
          ? "-"
          : value.toFixed(2)}
      </p>
    </div>
  );
}

function MyDraftedTeamPanel({
  detail,
}: {
  detail: DraftSessionDetailResponse;
}) {
  const roster = detail.user_roster;

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          My Drafted Team
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          Team Expected PPR
        </h2>
      </div>

      <div className="grid gap-3 p-5 sm:grid-cols-2 xl:grid-cols-4">
        <StatusMetric
          label="Team expected PPR"
          value={roster.total_estimated_ppr.toFixed(
            2,
          )}
        />
        <StatusMetric
          label="Draft score"
          value={`${roster.draft_grade} / ${roster.draft_score.toFixed(2)}`}
        />
        <StatusMetric
          label="Starters"
          value={`${roster.starter_slots_filled}/${roster.starter_count}`}
        />
        <StatusMetric
          label="Bench"
          value={`${roster.bench_slots_filled}/${roster.bench_count}`}
        />
        <StatusMetric
          label="Strong / Weak"
          value={`${roster.strongest_position ?? "-"} / ${roster.weakest_position ?? "-"}`}
        />
      </div>

      <div className="grid gap-3 px-5 pb-5 md:grid-cols-2">
        {roster.slots.map((slot) => (
          <RosterSlotRow
            key={slot.roster_slot}
            slot={slot}
          />
        ))}
      </div>

      <div className="border-t border-neutral-100 p-5">
        <h3 className="text-sm font-black uppercase tracking-wide text-neutral-950">
          Current Positional Needs
        </h3>
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
          {roster.position_needs.map((need) => (
            <div
              key={need.position}
              className="rounded-lg bg-neutral-50 px-3 py-2 text-center"
            >
              <p className="text-xs font-black uppercase tracking-wide text-red-700">
                {need.position}
              </p>
              <p className="mt-1 font-black text-neutral-950">
                {need.need_score.toFixed(2)}
              </p>
              <p className="text-[0.68rem] font-bold uppercase tracking-wide text-neutral-500">
                {need.current_total}/
                {need.required_starters}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function LeagueDraftGradesPanel({
  detail,
}: {
  detail: DraftSessionDetailResponse;
}) {
  const grades = [...detail.league_team_grades].sort(
    (first, second) =>
      second.draft_score - first.draft_score,
  );

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          Final Draft Grades
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          League Teams
        </h2>
      </div>

      <div className="divide-y divide-neutral-100">
        {grades.map((teamGrade) => (
          <div
            key={teamGrade.fantasy_team_id}
            className="grid gap-3 px-5 py-4 sm:grid-cols-[1fr_auto]"
          >
            <div className="min-w-0">
              <p className="truncate font-black text-neutral-950">
                {teamGrade.team_name}
              </p>
              <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                {teamGrade.manager_name ??
                  "No manager"}{" "}
                / Spot{" "}
                {teamGrade.draft_position ?? "-"}
              </p>
              <p className="mt-2 text-sm font-semibold text-neutral-600">
                Starters{" "}
                {teamGrade.starter_slots_filled}/
                {teamGrade.starter_count} / Bench{" "}
                {teamGrade.bench_slots_filled}/
                {teamGrade.bench_count} / Players{" "}
                {teamGrade.drafted_player_count}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-2 sm:w-44">
              <StatusMetric
                label="Grade"
                value={teamGrade.draft_grade}
                tone="red"
              />
              <StatusMetric
                label="Score"
                value={teamGrade.draft_score.toFixed(2)}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RosterSlotRow({
  slot,
}: {
  slot: DraftSessionDetailResponse["user_roster"]["slots"][number];
}) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-3">
      <p className="text-xs font-black uppercase tracking-wide text-red-700">
        {formatRosterSlot(slot.roster_slot)}
      </p>
      {slot.player ? (
        <div className="mt-3 flex items-center gap-3">
          <PlayerAvatar
            name={slot.player.display_name}
            headshot={slot.player.headshot}
            size="sm"
          />
          <div className="min-w-0">
            <p className="truncate font-black text-neutral-950">
              {slot.player.display_name}
            </p>
            <p className="text-xs font-bold uppercase tracking-wide text-neutral-500">
              {slot.player.position} /{" "}
              {getDraftValueShortLabel(slot.player)}{" "}
              {formatDraftNumber(
                getPrimaryDraftPpg(slot.player),
              )}
            </p>
            <div className="mt-2">
              <ByeWeekBadge
                byeWeek={slot.player.bye_week}
                showUnavailable
              />
            </div>
          </div>
        </div>
      ) : (
        <p className="mt-3 text-sm font-semibold text-neutral-500">
          Open
        </p>
      )}
    </div>
  );
}

function PlayerBoard({
  players,
  positionFilter,
  isUserTurn,
  allowOtherTeamPick,
  pendingPickPlayerId,
  onPositionFilterChange,
  onRecordPick,
}: {
  players: DraftBoardPlayer[];
  positionFilter: PositionFilter;
  isUserTurn: boolean;
  allowOtherTeamPick: boolean;
  pendingPickPlayerId: string | null;
  onPositionFilterChange: (
    value: PositionFilter,
  ) => void;
  onRecordPick: (
    player: DraftBoardPlayer,
    isUserPick: boolean,
  ) => void;
}) {
  const [searchQuery, setSearchQuery] =
    useState("");

  const visiblePlayers = useMemo(() => {
    const normalizedSearch =
      searchQuery.trim().toLowerCase();

    if (!normalizedSearch) {
      return players;
    }

    return players.filter((player) =>
      [
        player.display_name,
        player.position ?? "",
        player.team ?? "",
      ]
        .join(" ")
        .toLowerCase()
        .includes(normalizedSearch),
    );
  }, [players, searchQuery]);
  const valueColumnLabel =
    visiblePlayers.some(
      (player) =>
        player.value_source ===
        "2026_projection",
    )
      ? "Proj PPG"
      : visiblePlayers.some(
            (player) =>
              player.value_source ===
              "historical_fallback",
          )
        ? "Fallback PPG"
        : "PPG";

  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-black uppercase tracking-wider text-red-700">
              Available Players
            </p>
            <h2 className="mt-1 text-2xl font-black text-neutral-950">
              Find Your Player
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-neutral-600">
              Search for a player, then record who took them.
            </p>
          </div>

          <SettingSelect
            label="Position"
            value={positionFilter}
            onChange={(value) =>
              onPositionFilterChange(
                value as PositionFilter,
              )
            }
          >
            <option value="ALL">All</option>
            {POSITIONS.map((position) => (
              <option
                key={position}
                value={position}
              >
                {position}
              </option>
            ))}
          </SettingSelect>
        </div>

        <div className="relative mt-5">
          <Search
            size={19}
            className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-neutral-500"
          />
          <input
            value={searchQuery}
            onChange={(event) =>
              setSearchQuery(event.target.value)
            }
            placeholder="Search available players..."
            className="field-control px-4 py-3 pl-11 text-base font-semibold"
          />
        </div>
      </div>

      <div className="min-w-0 overflow-x-auto">
        <div className="hidden min-w-[48rem] grid-cols-[40px_minmax(160px,1fr)_48px_82px_64px_64px_64px_120px] gap-3 bg-neutral-50 px-5 py-3 text-xs font-black uppercase tracking-wide text-neutral-500 lg:grid">
          <span>Rank</span>
          <span>Player</span>
          <span>Pos</span>
          <span>{valueColumnLabel}</span>
          <span>ADP</span>
          <span>VOR</span>
          <span>Score</span>
          <span>Status and actions</span>
        </div>

        <div className="min-w-0 divide-y divide-neutral-100 lg:min-w-[48rem]">
          {visiblePlayers.length === 0 ? (
            <div className="px-5 py-10 text-center font-semibold text-neutral-500">
              No available players match your search.
            </div>
          ) : (
            visiblePlayers.map((player) => (
              <PlayerBoardRow
                key={player.player_id}
                player={player}
                isUserTurn={isUserTurn}
                allowOtherTeamPick={
                  allowOtherTeamPick
                }
                pendingPickPlayerId={
                  pendingPickPlayerId
                }
                onRecordPick={onRecordPick}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
}

function PlayerBoardRow({
  player,
  isUserTurn,
  allowOtherTeamPick,
  pendingPickPlayerId,
  onRecordPick,
}: {
  player: DraftBoardPlayer;
  isUserTurn: boolean;
  allowOtherTeamPick: boolean;
  pendingPickPlayerId: string | null;
  onRecordPick: (
    player: DraftBoardPlayer,
    isUserPick: boolean,
  ) => void;
}) {
  const isPending =
    pendingPickPlayerId === player.player_id;
  const isPickSaving =
    pendingPickPlayerId !== null;

  return (
    <article className="grid gap-3 px-5 py-3 lg:grid-cols-[40px_minmax(160px,1fr)_48px_82px_64px_64px_64px_120px] lg:items-center">
      <div className="lg:hidden">
        <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
          Rank
        </p>
        <p className="text-xl font-black text-neutral-950">
          {player.rank}
        </p>
      </div>

      <p className="hidden text-lg font-black text-neutral-950 lg:block">
        {player.rank}
      </p>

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
          <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500 lg:hidden">
            {player.position ?? "NFL"} /{" "}
            {player.team ?? "Free Agent"} /{" "}
            {getDraftValueShortLabel(player)}{" "}
            {formatDraftNumber(
              getPrimaryDraftPpg(player),
            )}
          </p>
          <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500 lg:hidden">
            {formatOptionalText(
              player.position_rank,
            )}{" "}
            / ADP {formatAdpValue(player)} / VOR{" "}
            {formatSignedDraftNumber(
              player.value_over_replacement,
            )}
          </p>
          <div className="mt-2">
            <ByeWeekBadge
              byeWeek={player.bye_week}
              showUnavailable
            />
          </div>
        </div>
      </div>

      <div className="hidden lg:block">
        <BoardMetric
          label="Position"
          value={player.position ?? "-"}
        />
      </div>

      <div className="hidden lg:block">
        <BoardMetric
          label={getDraftValueShortLabel(player)}
          value={formatDraftNumber(
            getPrimaryDraftPpg(player),
          )}
          tone="red"
        />
      </div>

      <div className="hidden lg:block">
        <BoardMetric
          label="ADP"
          value={formatAdpValue(player)}
        />
      </div>

      <div className="hidden lg:block">
        <BoardMetric
          label="VOR"
          value={formatSignedDraftNumber(
            player.value_over_replacement,
          )}
        />
      </div>

      <div className="hidden lg:block">
        <BoardMetric
          label="Score"
          value={formatDraftNumber(
            player.draft_score,
          )}
        />
      </div>

      <div className="min-w-0">
        <div className="grid gap-2">
          <button
            type="button"
            onClick={() =>
              onRecordPick(player, true)
            }
            disabled={!isUserTurn || isPickSaving}
            className="min-h-11 min-w-0 whitespace-normal rounded-lg bg-red-700 px-3 py-2 text-xs font-black uppercase tracking-wide leading-tight text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
          >
            {isPending ? "Drafting..." : "Draft"}
          </button>
          {!isUserTurn && allowOtherTeamPick && (
            <button
              type="button"
              onClick={() =>
                onRecordPick(player, false)
              }
              disabled={isPickSaving}
              className="min-h-11 min-w-0 whitespace-normal rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs font-black uppercase tracking-wide leading-tight text-neutral-700 transition hover:bg-neutral-100"
            >
              {isPending
                ? "Saving..."
                : "Taken By Other Team"}
            </button>
          )}
        </div>
        {!isUserTurn && (
          <p className="mt-1 text-[0.68rem] font-semibold text-neutral-500">
            {allowOtherTeamPick
              ? "Track the outside league until your pick."
              : "Drafting unlocks on your pick."}
          </p>
        )}
      </div>
    </article>
  );
}

function BoardMetric({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: string;
  tone?: "default" | "red";
}) {
  return (
    <div>
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500 xl:hidden">
        {label}
      </p>
      <p
        className={[
          "font-black",
          tone === "red"
            ? "text-red-700"
            : "text-neutral-800",
        ].join(" ")}
      >
        {value}
      </p>
    </div>
  );
}

function DraftHistory({
  picks,
}: {
  picks: DraftPickResponse[];
}) {
  return (
    <div className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <h2 className="text-2xl font-black text-neutral-950">
          Draft History
        </h2>
      </div>
      <div className="max-h-96 divide-y divide-neutral-100 overflow-y-auto">
        {picks.length === 0 ? (
          <div className="p-6 text-center font-semibold text-neutral-500">
            No picks recorded.
          </div>
        ) : (
          picks
            .slice()
            .reverse()
            .map((pick) => (
              <div
                key={pick.id}
                className="flex items-center justify-between gap-3 px-5 py-3"
              >
                <div className="min-w-0">
                  <p className="truncate font-black text-neutral-950">
                    {pick.overall_pick}.{" "}
                    {pick.display_name}
                  </p>
                  <p className="text-xs font-bold uppercase tracking-wide text-neutral-500">
                    Round {pick.round} /{" "}
                    {formatDraftPickTeamLabel(pick)}
                  </p>
                </div>
                <p className="shrink-0 text-xs font-black uppercase tracking-wide text-red-700">
                  {pick.position}
                </p>
              </div>
            ))
        )}
      </div>
    </div>
  );
}

function LeagueAwareTestDetails({
  detail,
  league,
  teamAnalytics,
}: {
  detail: DraftSessionDetailResponse;
  league: FantasyLeague | null;
  teamAnalytics: TeamAnalytics | null;
}) {
  const recommendation =
    detail.recommendation;

  return (
    <details className="surface p-5">
      <summary className="cursor-pointer text-sm font-black uppercase tracking-wide text-neutral-950">
        League-Aware Test Details
      </summary>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <DebugMetric
          label="League ID"
          value={
            detail.session.league_id?.toString() ??
            "-"
          }
        />
        <DebugMetric
          label="Team count"
          value={String(
            league?.team_count ??
              detail.session.team_count,
          )}
        />
        <DebugMetric
          label="Scoring format"
          value={formatScoringFormat(
            league?.scoring_format ??
              detail.session.scoring_format,
          )}
        />
        <DebugMetric
          label="Starter slots"
          value={
            teamAnalytics?.starter_slots.join(
              ", ",
            ) ??
            (league
              ? formatRosterSummary(league)
              : "-")
          }
        />
        <DebugMetric
          label="Replacement levels"
          value={formatRecord(
            recommendation?.replacement_levels ??
              detail.board?.replacement_levels ??
              {},
          )}
        />
        <DebugMetric
          label="Position needs"
          value={
            recommendation
              ? recommendation.position_needs
                  .map(
                    (need) =>
                      `${need.position} ${need.need_score.toFixed(2)}`,
                  )
                  .join(", ")
              : formatRecord(
                  teamAnalytics?.position_needs ??
                    {},
                )
          }
        />
        <DebugMetric
          label="Strongest position"
          value={
            teamAnalytics?.strongest_position ??
            recommendation?.team_context
              .strongest_position ??
            "-"
          }
        />
        <DebugMetric
          label="Weakest position"
          value={
            teamAnalytics?.weakest_position ??
            recommendation?.team_context
              .weakest_position ??
            "-"
          }
        />
        <DebugMetric
          label="Current roster counts"
          value={formatRecord(
            recommendation?.roster_counts ??
              teamAnalytics?.position_counts ??
              {},
          )}
        />
      </div>
    </details>
  );
}

function DebugMetric({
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
      <p className="mt-1 break-words text-sm font-black text-neutral-950">
        {value || "-"}
      </p>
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
  tone?: "default" | "dark" | "red";
}) {
  const className =
    tone === "red"
      ? "bg-red-700 text-white"
      : tone === "dark"
        ? "bg-neutral-900 text-white"
        : "bg-neutral-50 text-neutral-950";

  return (
    <div className={`rounded-lg px-3 py-3 ${className}`}>
      <p
        className={[
          "text-[0.68rem] font-black uppercase tracking-wide",
          tone === "default"
            ? "text-neutral-500"
            : "text-white/70",
        ].join(" ")}
      >
        {label}
      </p>
      <p className="mt-1 font-black">
        {value}
      </p>
    </div>
  );
}

function ErrorBanner({
  message,
}: {
  message: string;
}) {
  return (
    <div className="mt-5 flex items-start gap-3 border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
      <AlertCircle
        size={18}
        className="mt-0.5 shrink-0"
      />
      <p>{message}</p>
    </div>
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

function NumberInput({
  label,
  value,
  min,
  max,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
}) {
  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>
      <input
        type="number"
        min={min}
        max={max}
        value={value}
        onChange={(event) =>
          onChange(
            clampInteger(
              Number(event.target.value),
              min,
              max,
            ),
          )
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

function formatDraftStatus(status: string) {
  if (status === "in_progress") {
    return "Draft in progress";
  }

  if (status === "complete") {
    return "Draft complete";
  }

  return status
    .split("_")
    .filter(Boolean)
    .map(
      (word) =>
        `${word[0]?.toUpperCase() ?? ""}${word.slice(1)}`,
    )
    .join(" ");
}

function formatCurrentTeamLabel(
  state: DraftSessionDetailResponse["pick_state"],
) {
  if (state.team_currently_selecting_name) {
    return state.team_currently_selecting_name;
  }

  if (state.team_currently_selecting) {
    return `Team ${state.team_currently_selecting}`;
  }

  return "Complete";
}

function formatOnClockLabel(
  state: DraftSessionDetailResponse["pick_state"],
) {
  const teamLabel = formatCurrentTeamLabel(state);

  if (
    state.manager_currently_selecting_name &&
    teamLabel !== "Complete"
  ) {
    return `${teamLabel} / ${state.manager_currently_selecting_name}`;
  }

  return teamLabel;
}

function preserveLiveBoardAfterFastPick(
  currentDetail: DraftSessionDetailResponse,
  nextDetail: DraftSessionDetailResponse,
) {
  if (nextDetail.board || nextDetail.recommendation) {
    return nextDetail;
  }

  return {
    ...nextDetail,
    board: currentDetail.board,
    recommendation:
      currentDetail.recommendation,
  };
}

function formatDraftPickTeamLabel(
  pick: DraftPickResponse,
) {
  const teamLabel =
    pick.fantasy_team_name ??
    `Draft spot ${pick.drafting_team_position}`;

  if (pick.fantasy_team_manager_name) {
    return `${teamLabel} / ${pick.fantasy_team_manager_name}`;
  }

  if (pick.is_user_pick) {
    return `${teamLabel} / My pick`;
  }

  return teamLabel;
}

function applyLeagueToSetup(
  setup: SetupForm,
  league: FantasyLeague,
): SetupForm {
  const leagueSettings =
    getLeagueSettings(league);

  return {
    ...setup,
    leagueMode: "existing",
    selectedLeagueId: league.id,
    leagueName: league.name,
    teamCount: league.team_count,
    roundCount: league.draft_rounds,
    scoringFormat: league.scoring_format,
    draftType: league.draft_type,
    leagueSettings,
  };
}

function leagueFromSetup(
  setup: SetupForm,
): LeagueSettings & {
  name: string;
  season: number;
} {
  return {
    ...setup.leagueSettings,
    name: setup.leagueName,
    season: DRAFT_ANALYSIS_SEASON,
  };
}

function readDraftDefaultSetup(): Partial<SetupForm> {
  if (typeof window === "undefined") {
    return {};
  }

  try {
    const rawDefaults = window.localStorage.getItem(
      DRAFT_DEFAULT_SETTINGS_STORAGE_KEY,
    );

    if (!rawDefaults) {
      return {};
    }

    const parsedDefaults = JSON.parse(
      rawDefaults,
    ) as Partial<LeagueSettings>;
    const leagueSettings = {
      ...DEFAULT_LEAGUE_SETTINGS,
      ...parsedDefaults,
    };

    return {
      leagueMode: "manual",
      selectedLeagueId: null,
      teamCount: leagueSettings.team_count,
      roundCount: leagueSettings.draft_rounds,
      scoringFormat: leagueSettings.scoring_format,
      draftType: leagueSettings.draft_type,
      leagueSettings,
    };
  } catch {
    return {};
  }
}

function getLeagueSettings(
  league: FantasyLeague,
): LeagueSettings {
  return {
    scoring_format: league.scoring_format,
    reception_points: league.reception_points,
    passing_yards_per_point:
      league.passing_yards_per_point,
    passing_td_points:
      league.passing_td_points,
    interception_points:
      league.interception_points,
    rushing_yards_per_point:
      league.rushing_yards_per_point,
    rushing_td_points:
      league.rushing_td_points,
    receiving_yards_per_point:
      league.receiving_yards_per_point,
    receiving_td_points:
      league.receiving_td_points,
    team_count: league.team_count,
    qb_slots: league.qb_slots,
    rb_slots: league.rb_slots,
    wr_slots: league.wr_slots,
    te_slots: league.te_slots,
    flex_slots: league.flex_slots,
    superflex_slots: league.superflex_slots,
    dst_slots: league.dst_slots,
    bench_slots: league.bench_slots,
    ir_slots: league.ir_slots,
    draft_type: league.draft_type,
    draft_rounds: league.draft_rounds,
    draft_status: league.draft_status,
    draft_scheduled_at: league.draft_scheduled_at,
    draft_pick_seconds: league.draft_pick_seconds,
    draft_order_type: league.draft_order_type,
    draft_order_locked: league.draft_order_locked,
    draft_autostart: league.draft_autostart,
    draft_room_note: league.draft_room_note,
    use_faab: league.use_faab,
    faab_budget: league.faab_budget,
    waiver_rule: league.waiver_rule,
    waiver_priority_rule:
      league.waiver_priority_rule,
    waiver_clear_day: league.waiver_clear_day,
    waiver_clear_time: league.waiver_clear_time,
    dropped_player_waiver_days:
      league.dropped_player_waiver_days,
    allow_zero_faab_bids: league.allow_zero_faab_bids,
    trade_review_hours: league.trade_review_hours,
    trade_deadline_week: league.trade_deadline_week,
    playoff_team_count:
      league.playoff_team_count,
    playoff_start_week:
      league.playoff_start_week,
    commissioner_note: league.commissioner_note,
  };
}

function formatRosterSummary(
  league: Pick<
    LeagueSettings,
    | "qb_slots"
    | "rb_slots"
    | "wr_slots"
    | "te_slots"
    | "flex_slots"
    | "superflex_slots"
    | "dst_slots"
  >,
) {
  return [
    ["QB", league.qb_slots],
    ["RB", league.rb_slots],
    ["WR", league.wr_slots],
    ["TE", league.te_slots],
    ["FLEX", league.flex_slots],
    ["SUPERFLEX", league.superflex_slots],
    ["DST", league.dst_slots],
  ]
    .filter(([, count]) => Number(count) > 0)
    .map(
      ([label, count]) => `${count} ${label}`,
    )
    .join(" / ");
}

function formatDraftType(
  draftType: string,
) {
  return draftType === "linear"
    ? "Linear"
    : "Snake";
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

function formatRecord(
  values: Record<string, number>,
) {
  const entries = Object.entries(values);

  if (entries.length === 0) {
    return "-";
  }

  return entries
    .map(
      ([key, value]) =>
        `${key} ${Number(value).toFixed(2)}`,
    )
    .join(", ");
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

function readInitialLeagueId() {
  if (typeof window === "undefined") {
    return null;
  }

  const value = new URLSearchParams(
    window.location.search,
  ).get("leagueId");
  const parsedValue = Number(value);

  return Number.isInteger(parsedValue) &&
    parsedValue > 0
    ? parsedValue
    : null;
}

function isNativeLeague(
  league: FantasyLeague,
) {
  return Boolean(
    league.provider === "fantasy_iq" &&
      league.commissioner_user_id,
  );
}

function getDraftClockLabel({
  startedAt,
  pausedRemainingSeconds,
  pickClockSeconds,
  isComplete,
  now,
}: {
  startedAt: string | null;
  pausedRemainingSeconds: number | null;
  pickClockSeconds: number;
  isComplete: boolean;
  now: number;
}) {
  if (isComplete) {
    return "Done";
  }

  if (pausedRemainingSeconds !== null) {
    return formatClockSeconds(
      pausedRemainingSeconds,
    );
  }

  if (!startedAt) {
    return formatClockSeconds(
      pickClockSeconds,
    );
  }

  const elapsedSeconds = Math.max(
    Math.floor(
      (now - new Date(startedAt).getTime()) / 1000,
    ),
    0,
  );

  return formatClockSeconds(
    Math.max(
      pickClockSeconds - elapsedSeconds,
      0,
    ),
  );
}

function formatClockSeconds(seconds: number) {
  const normalizedSeconds = Math.max(
    Math.floor(seconds),
    0,
  );
  const minutes = Math.floor(normalizedSeconds / 60);
  const remainingSeconds = normalizedSeconds % 60;

  if (minutes === 0) {
    return `${remainingSeconds}s`;
  }

  return `${minutes}:${remainingSeconds.toString().padStart(2, "0")}`;
}

function readInitialSessionId() {
  if (typeof window === "undefined") {
    return null;
  }

  const value = new URLSearchParams(
    window.location.search,
  ).get("sessionId");
  const parsedValue = Number(value);

  return Number.isInteger(parsedValue) &&
    parsedValue > 0
    ? parsedValue
    : null;
}

function getReadableErrorMessage(
  error: unknown,
  fallback = "Draft Assistant request failed.",
) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return fallback;
}

function isDraftSessionNotFoundError(
  error: unknown,
) {
  return (
    error instanceof Error &&
    error.message
      .toLowerCase()
      .includes("draft session not found")
  );
}

function isAbortError(error: unknown) {
  return (
    error instanceof DOMException &&
    error.name === "AbortError"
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

function formatRosterSlot(slot: string) {
  return slot.replace("-", " ");
}

function formatSignedNumber(value: number) {
  const prefix = value > 0 ? "+" : "";

  return `${prefix}${value.toFixed(2)}`;
}

function buildDraftAIRequest(
  detail: DraftSessionDetailResponse,
  league: FantasyLeague | null,
): AIDraftAnalysisRequest | null {
  const recommendation =
    detail.recommendation;

  if (
    !recommendation ||
    !detail.pick_state.is_user_turn
  ) {
    return null;
  }

  const candidatePlayers = [
    recommendation.recommended_player,
    ...recommendation.alternatives.slice(0, 4),
  ];

  return {
    league_id: detail.session.league_id ?? 0,
    is_user_turn:
      detail.pick_state.is_user_turn,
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
      league_format: league
        ? {
            team_count: league.team_count,
            scoring_format:
              league.scoring_format,
            qb_slots: league.qb_slots,
            rb_slots: league.rb_slots,
            wr_slots: league.wr_slots,
            te_slots: league.te_slots,
            flex_slots:
              league.flex_slots,
            superflex_slots:
              league.superflex_slots,
            dst_slots: league.dst_slots,
            bench_slots:
              league.bench_slots,
          }
        : {
            team_count:
              detail.session.team_count,
            scoring_format:
              detail.session.scoring_format,
            qb_slots: detail.session.qb_slots,
            rb_slots: detail.session.rb_slots,
            wr_slots: detail.session.wr_slots,
            te_slots: detail.session.te_slots,
            flex_slots: detail.session.flex_slots,
            superflex_slots:
              detail.session.superflex_slots,
            dst_slots: detail.session.dst_slots,
            bench_slots:
              detail.session.bench_slots,
            draft_type:
              detail.session.draft_type,
            draft_rounds:
              detail.session.round_count,
            draft_pick_seconds:
              detail.session.draft_pick_seconds,
          },
    },
  };
}

function buildDraftAIRequestKey(
  detail: DraftSessionDetailResponse | null,
) {
  if (
    !detail?.recommendation ||
    !detail.pick_state.is_user_turn
  ) {
    return null;
  }

  return [
    detail.session.id,
    detail.pick_state.overall_pick,
    detail.recommendation.recommended_player
      .player_id,
  ].join(":");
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

function resolveFinalDraftDecision(
  recommendation: DraftRecommendationResponse,
  aiAnalysis: AIAdvisorResponse | null,
) {
  const backendFinalPlayer =
    recommendation.recommendation_source ===
      "ai_override" &&
    recommendation.final_recommended_player
      ? recommendation.final_recommended_player
      : null;

  if (backendFinalPlayer) {
    return {
      player: backendFinalPlayer,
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
