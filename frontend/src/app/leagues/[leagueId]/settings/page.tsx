"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  LoaderCircle,
  Play,
  Trash2,
} from "lucide-react";

import { LeagueDataPage } from "@/components/league/league-data-page";
import { LeagueSettingsEditor } from "@/components/league/league-settings-editor";
import {
  getLeagueDraftState,
  startLeagueDraftCountdown,
  updateFantasyLeague,
  deleteFantasyLeague,
} from "@/lib/fantasy-team-api";
import {
  formatDraftType,
  formatScoringFormat,
  getReadableErrorMessage,
  isAbortError,
  toLeagueUpdate,
} from "@/lib/league-format";
import type {
  FantasyLeague,
  FantasyLeagueUpdate,
  LeagueDraftState,
} from "@/types/fantasy-team";

export default function LeagueSettingsPage() {
  return (
    <LeagueDataPage>
      {(league) => (
        <SettingsEditor league={league} />
      )}
    </LeagueDataPage>
  );
}

function SettingsEditor({
  league,
}: {
  league: FantasyLeague;
}) {
  const router = useRouter();
  const [draftLeague, setDraftLeague] =
    useState<FantasyLeagueUpdate>({
      ...league,
    });
  const [draftState, setDraftState] =
    useState<LeagueDraftState | null>(null);
  const [isSaving, setIsSaving] =
    useState(false);
  const [isDraftLoading, setIsDraftLoading] =
    useState(true);
  const [isLaunchingDraft, setIsLaunchingDraft] =
    useState(false);
  const [isDeletingLeague, setIsDeletingLeague] =
    useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const canEdit =
    league.current_user_role === "commissioner";

  useEffect(() => {
    const controller = new AbortController();

    async function loadDraftState() {
      try {
        setDraftState(
          await getLeagueDraftState(
            league.id,
            controller.signal,
          ),
        );
      } catch (requestError) {
        if (isAbortError(requestError)) {
          return;
        }

        setError(
          getReadableErrorMessage(
            requestError,
            "Draft state could not be loaded.",
          ),
        );
      } finally {
        if (!controller.signal.aborted) {
          setIsDraftLoading(false);
        }
      }
    }

    void loadDraftState();
    const interval = window.setInterval(() => {
      void loadDraftState();
    }, 2500);

    return () => {
      window.clearInterval(interval);
      controller.abort();
    };
  }, [league.id]);

  function updateDraft(
    values: FantasyLeagueUpdate,
  ) {
    if (!canEdit) {
      return;
    }

    setDraftLeague((currentLeague) => ({
      ...currentLeague,
      ...values,
    }));
    setMessage("");
    setError("");
  }

  async function saveLeague() {
    if (!canEdit) {
      setError("Commissioner access is required to edit league settings.");
      return;
    }

    setIsSaving(true);
    setMessage("");
    setError("");

    try {
      const updatedLeague =
        await updateFantasyLeague(
          league.id,
          toLeagueUpdate(draftLeague),
        );
      setDraftLeague(updatedLeague);
      setMessage("League settings saved.");
    } catch (requestError) {
      console.error(requestError);
      setError(
        getReadableErrorMessage(
          requestError,
          "League settings could not be saved.",
        ),
      );
    } finally {
      setIsSaving(false);
    }
  }

  async function startDraftFromSettings() {
    if (!canEdit) {
      setError("Commissioner access is required to start a draft.");
      return;
    }

    setIsLaunchingDraft(true);
    setMessage("");
    setError("");

    try {
      const updatedLeague =
        await updateFantasyLeague(
          league.id,
          toLeagueUpdate(draftLeague),
        );
      setDraftLeague(updatedLeague);

      const launchResponse =
        await startLeagueDraftCountdown(league.id);
      setDraftState({
        league_id: launchResponse.league_id,
        draft_session_id:
          launchResponse.draft_session_id,
        draft_status: launchResponse.draft_status,
        draft_pick_seconds:
          launchResponse.draft_pick_seconds,
        draft_scheduled_at:
          launchResponse.draft_scheduled_at,
        enter_url: launchResponse.enter_url,
        current_overall_pick: null,
        current_round: null,
        current_pick_in_round: null,
        current_draft_spot: null,
        current_team_id: null,
        current_team_name: null,
        current_manager_name: null,
      });
      router.push(launchResponse.enter_url);
    } catch (requestError) {
      setError(
        getReadableErrorMessage(
          requestError,
          "Draft could not be started.",
        ),
      );
    } finally {
      setIsLaunchingDraft(false);
    }
  }

  function openDraftAssistant() {
    if (draftState?.enter_url) {
      router.push(draftState.enter_url);
    }
  }

  async function deleteLeague() {
    if (!canEdit) return;
    if (!window.confirm(`Permanently delete ${league.name} and all league data?`)) {
      return;
    }

    setIsDeletingLeague(true);
    setError("");
    try {
      await deleteFantasyLeague(league.id);
      router.replace("/dashboard");
    } catch (requestError) {
      setError(
        getReadableErrorMessage(requestError, "The league could not be deleted."),
      );
      setIsDeletingLeague(false);
    }
  }

  return (
    <div className="space-y-5">
      {message && (
        <div className="flex items-center gap-3 rounded-lg border border-green-200 bg-green-50 px-5 py-4 font-semibold text-green-700">
          <CheckCircle2 size={18} />
          <p>{message}</p>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0"
          />
          <p>{error}</p>
        </div>
      )}

      <DraftSettingsActionPanel
        league={draftLeague}
        draftState={draftState}
        canEdit={canEdit}
        isDraftLoading={isDraftLoading}
        isLaunchingDraft={isLaunchingDraft}
        onStartDraft={startDraftFromSettings}
        onOpenDraft={openDraftAssistant}
      />

      <LeagueSettingsEditor
        league={draftLeague}
        submitLabel={
          canEdit ? "Save Settings" : "Commissioner Only"
        }
        isSaving={isSaving}
        canEdit={canEdit}
        draftConfigurationLocked={Boolean(
          draftState?.draft_status &&
            draftState.draft_status !== "unscheduled",
        )}
        onUpdate={updateDraft}
        onSubmit={saveLeague}
      />

      {canEdit && (
        <section className="surface border border-red-200 p-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-xs font-black uppercase tracking-wider text-red-700">
                Delete League
              </p>
              <h2 className="mt-1 text-lg font-black text-neutral-950">
                Permanently remove {league.name}
              </h2>
            </div>
            <button
              type="button"
              onClick={() => void deleteLeague()}
              disabled={isDeletingLeague}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase text-white transition hover:bg-red-800 disabled:bg-neutral-400"
            >
              {isDeletingLeague ? (
                <LoaderCircle size={17} className="animate-spin" />
              ) : (
                <Trash2 size={17} />
              )}
              Delete League
            </button>
          </div>
        </section>
      )}
    </div>
  );
}

function DraftSettingsActionPanel({
  league,
  draftState,
  canEdit,
  isDraftLoading,
  isLaunchingDraft,
  onStartDraft,
  onOpenDraft,
}: {
  league: FantasyLeagueUpdate;
  draftState: LeagueDraftState | null;
  canEdit: boolean;
  isDraftLoading: boolean;
  isLaunchingDraft: boolean;
  onStartDraft: () => void;
  onOpenDraft: () => void;
}) {
  const hasActiveDraft = Boolean(draftState?.enter_url);

  return (
    <div className="surface overflow-hidden">
      <div className="grid gap-4 border-b border-neutral-100 px-5 py-5 lg:grid-cols-[1fr_auto] lg:items-center">
        <div>
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            Draft Launch
          </p>
          <h2 className="mt-1 text-2xl font-black text-neutral-950">
            Configure here, draft in the Draft Assistant
          </h2>
          <p className="mt-2 max-w-3xl text-sm font-semibold leading-6 text-neutral-600">
            The settings below control the league draft session. Starting from
            here saves the current setup first, then opens the shared Draft
            Assistant room.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {isDraftLoading ? (
            <button
              type="button"
              disabled
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-neutral-300 px-5 py-3 text-sm font-black uppercase tracking-wide text-white"
            >
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
              Checking Draft
            </button>
          ) : hasActiveDraft ? (
            <button
              type="button"
              onClick={onOpenDraft}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
            >
              <ClipboardList size={17} />
              Open Draft Assistant
            </button>
          ) : (
            <button
              type="button"
              onClick={onStartDraft}
              disabled={!canEdit || isLaunchingDraft}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400"
            >
              {isLaunchingDraft ? (
                <LoaderCircle
                  size={17}
                  className="animate-spin"
                />
              ) : (
                <Play size={17} />
              )}
              Save & Start Countdown
            </button>
          )}
        </div>
      </div>

      <div className="grid gap-4 p-5 md:grid-cols-3">
        <DraftControlMetric
          label="League"
          value={`${league.team_count ?? 0}-Team ${formatScoringFormat(String(league.scoring_format ?? "ppr"))}`}
        />
        <DraftControlMetric
          label="Format"
          value={`${formatDraftType(String(league.draft_type ?? "snake"))} / ${league.draft_rounds ?? 15} rounds`}
        />
        <DraftControlMetric
          label="Clock"
          value={`${league.draft_pick_seconds ?? 90}s per pick`}
        />
      </div>
    </div>
  );
}

function DraftControlMetric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-neutral-50 px-4 py-3">
      <p className="text-xs font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>
      <p className="mt-1 font-black text-neutral-950">
        {value}
      </p>
    </div>
  );
}
