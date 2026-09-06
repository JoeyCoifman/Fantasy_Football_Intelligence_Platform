"use client";

import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  LoaderCircle,
  Save,
  Settings2,
  SlidersHorizontal,
  Users,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useState,
} from "react";

import { PageHeader } from "@/components/platform-ui";
import {
  getFantasyLeague,
  listFantasyLeagues,
  updateFantasyLeague,
} from "@/lib/fantasy-team-api";
import type {
  FantasyDraftType,
  FantasyLeague,
  FantasyLeagueUpdate,
  FantasyScoringFormat,
} from "@/types/fantasy-team";

type SaveStatus =
  | "idle"
  | "loading"
  | "saving"
  | "saved"
  | "error";

const DRAFT_DEFAULT_SETTINGS_STORAGE_KEY =
  "fantasy-iq-draft-default-settings";

const DEFAULT_PLATFORM_DRAFT_SETTINGS: FantasyLeagueUpdate =
  {
    scoring_format: "ppr",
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
    draft_pick_seconds: 90,
  };

export default function SettingsPage() {
  const [leagues, setLeagues] = useState<
    FantasyLeague[]
  >([]);
  const [selectedLeagueId, setSelectedLeagueId] =
    useState<number | null>(null);
  const [league, setLeague] =
    useState<FantasyLeague | null>(null);
  const [draftLeague, setDraftLeague] =
    useState<FantasyLeagueUpdate | null>(
      null,
    );
  const [status, setStatus] =
    useState<SaveStatus>("loading");
  const [message, setMessage] = useState("");
  const [
    platformDraftDefaults,
    setPlatformDraftDefaults,
  ] = useState<FantasyLeagueUpdate>(() =>
    readPlatformDraftDefaults(),
  );
  const [
    platformDraftMessage,
    setPlatformDraftMessage,
  ] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    void listFantasyLeagues(controller.signal)
      .then((nextLeagues) => {
        setLeagues(nextLeagues);
        const firstLeague =
          nextLeagues[0] ?? null;
        setSelectedLeagueId(
          firstLeague?.id ?? null,
        );
        if (!firstLeague) {
          setStatus("idle");
        }
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        console.error(error);
        setStatus("error");
        setMessage(getReadableErrorMessage(error));
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (selectedLeagueId === null) {
      return;
    }

    const controller = new AbortController();

    void getFantasyLeague(
      selectedLeagueId,
      controller.signal,
    )
      .then((nextLeague) => {
        setLeague(nextLeague);
        setDraftLeague(nextLeague);
        setStatus("idle");
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        console.error(error);
        setStatus("error");
        setMessage(getReadableErrorMessage(error));
      });

    return () => controller.abort();
  }, [selectedLeagueId]);

  const hasChanges = useMemo(() => {
    if (!league || !draftLeague) {
      return false;
    }

    return (
      JSON.stringify(toLeagueUpdate(league)) !==
      JSON.stringify(toLeagueUpdate(draftLeague))
    );
  }, [draftLeague, league]);

  function update(
    values: FantasyLeagueUpdate,
  ) {
    setDraftLeague((currentLeague) =>
      currentLeague
        ? normalizeLeagueDraftRounds({
            ...currentLeague,
            ...values,
          })
        : currentLeague,
    );
    setStatus("idle");
    setMessage("");
  }

  function selectLeague(
    leagueId: number | null,
  ) {
    setSelectedLeagueId(leagueId);
    setStatus(leagueId === null ? "idle" : "loading");
    setMessage("");
  }

  async function saveSettings() {
    if (
      selectedLeagueId === null ||
      !draftLeague
    ) {
      return;
    }

    setStatus("saving");
    setMessage("");

    try {
      const updatedLeague =
        await updateFantasyLeague(
          selectedLeagueId,
          toLeagueUpdate(draftLeague),
        );

      setLeague(updatedLeague);
      setDraftLeague(updatedLeague);
      setLeagues((currentLeagues) =>
        currentLeagues.map((item) =>
          item.id === updatedLeague.id
            ? updatedLeague
            : item,
        ),
      );
      setStatus("saved");
      setMessage("Settings saved");
    } catch (error) {
      console.error(error);
      setStatus("error");
      setMessage(getReadableErrorMessage(error));
    }
  }

  function updatePlatformDraftDefaults(
    values: FantasyLeagueUpdate,
  ) {
    setPlatformDraftDefaults((currentDefaults) =>
      normalizeLeagueDraftRounds({
        ...currentDefaults,
        ...values,
      }),
    );
    setPlatformDraftMessage("");
  }

  function savePlatformDraftDefaults() {
    window.localStorage.setItem(
      DRAFT_DEFAULT_SETTINGS_STORAGE_KEY,
      JSON.stringify(
        normalizeLeagueDraftRounds(
          platformDraftDefaults,
        ),
      ),
    );
    setPlatformDraftMessage(
      "Platform draft defaults saved",
    );
  }

  return (
    <section className="mx-auto max-w-6xl">
      <PageHeader
        eyebrow="League Profiles"
        title="Settings"
        description="Choose the league profile Fantasy IQ should use for My Team, Draft Assistant, and the Draft Simulator."
      />

      {status === "error" && message && (
        <ErrorBanner message={message} />
      )}

      <PlatformDraftDefaultsForm
        settings={platformDraftDefaults}
        message={platformDraftMessage}
        onUpdate={updatePlatformDraftDefaults}
        onSave={savePlatformDraftDefaults}
      />

      {leagues.length === 0 &&
      status !== "loading" ? (
        <div className="surface mt-6 p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-neutral-900 text-white">
            <Users size={22} />
          </div>
          <h2 className="mt-4 text-2xl font-black text-neutral-950">
            No League Profiles Yet
          </h2>
          <p className="mx-auto mt-2 max-w-xl text-sm font-semibold leading-6 text-neutral-500">
            Create a league from My Team or Draft Assistant first. A league profile stores the rules Fantasy IQ uses for roster needs, recommendations, and mock drafts.
          </p>
        </div>
      ) : (
        <div className="mt-6 grid items-start gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
          <LeagueProfileList
            leagues={leagues}
            selectedLeagueId={selectedLeagueId}
            onSelectLeague={selectLeague}
          />

          <div className="surface overflow-hidden">
            <div className="border-b border-neutral-100 bg-[linear-gradient(180deg,#ffffff,#f8fafc)] px-5 py-5">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <div className="flex items-center gap-3">
                    <div className="rounded-lg bg-neutral-900 p-3 text-white">
                      <SlidersHorizontal size={22} />
                    </div>
                    <div className="min-w-0">
                      <h2 className="truncate text-2xl font-black text-neutral-950">
                        {draftLeague?.name ??
                          "League Settings"}
                      </h2>
                      <p className="mt-1 text-sm font-semibold text-neutral-500">
                        A league profile is just the rule set for one fantasy league.
                      </p>
                    </div>
                  </div>
                </div>

                {status === "saved" && (
                  <span className="inline-flex items-center gap-2 rounded-lg bg-green-50 px-3 py-2 text-sm font-black text-green-700">
                    <CheckCircle2 size={16} />
                    {message}
                  </span>
                )}
              </div>
            </div>

            {status === "loading" ||
            !draftLeague ? (
              <div className="flex min-h-64 items-center justify-center">
                <div className="flex items-center gap-2 font-semibold text-neutral-500">
                  <LoaderCircle
                    size={18}
                    className="animate-spin"
                  />
                  Loading league profile...
                </div>
              </div>
            ) : (
              <LeagueSettingsForm
                league={draftLeague}
                hasChanges={hasChanges}
                isSaving={status === "saving"}
                onUpdate={update}
                onSave={saveSettings}
              />
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function PlatformDraftDefaultsForm({
  settings,
  message,
  onUpdate,
  onSave,
}: {
  settings: FantasyLeagueUpdate;
  message: string;
  onUpdate: (
    values: FantasyLeagueUpdate,
  ) => void;
  onSave: () => void;
}) {
  return (
    <div className="surface mt-6 overflow-hidden">
      <div className="border-b border-neutral-100 bg-[linear-gradient(180deg,#ffffff,#f8fafc)] px-5 py-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex min-w-0 items-start gap-3">
            <div className="rounded-lg bg-neutral-900 p-3 text-white">
              <Settings2 size={22} />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-black uppercase tracking-wider text-red-700">
                Platform Drafts
              </p>
              <h2 className="mt-1 text-2xl font-black text-neutral-950">
                Standalone Draft Defaults
              </h2>
              <p className="mt-1 text-sm font-semibold leading-6 text-neutral-500">
                Used only when you start a draft from Draft Assistant outside a native league.
              </p>
            </div>
          </div>

          {message && (
            <span className="inline-flex items-center gap-2 rounded-lg bg-green-50 px-3 py-2 text-sm font-black text-green-700">
              <CheckCircle2 size={16} />
              {message}
            </span>
          )}
        </div>
      </div>

      <div className="space-y-6 p-5">
        <SettingsSection
          icon={<SlidersHorizontal size={19} />}
          title="Draft Rules"
          description="These defaults keep quick drafts consistent without touching league-specific settings."
        >
          <NumberInput
            label="Teams"
            value={settings.team_count ?? 12}
            min={2}
            max={32}
            onChange={(value) =>
              onUpdate({ team_count: value })
            }
          />
          <NumberInput
            label="Draft rounds"
            value={settings.draft_rounds ?? 15}
            min={minimumDraftRounds(settings)}
            max={40}
            onChange={(value) =>
              onUpdate({ draft_rounds: value })
            }
          />
          <NumberInput
            label="Pick clock seconds"
            value={settings.draft_pick_seconds ?? 90}
            min={15}
            max={600}
            onChange={(value) =>
              onUpdate({
                draft_pick_seconds: value,
              })
            }
          />
          <SegmentedControl
            label="Scoring format"
            value={settings.scoring_format ?? "ppr"}
            options={[
              {
                label: "Standard",
                value: "standard",
              },
              {
                label: "Half PPR",
                value: "half_ppr",
              },
              {
                label: "PPR",
                value: "ppr",
              },
            ]}
            onChange={(value) =>
              onUpdate({
                scoring_format:
                  value as FantasyScoringFormat,
              })
            }
          />
          <SegmentedControl
            label="Draft type"
            value={settings.draft_type ?? "snake"}
            options={[
              {
                label: "Snake",
                value: "snake",
              },
              {
                label: "Linear",
                value: "linear",
              },
            ]}
            onChange={(value) =>
              onUpdate({
                draft_type:
                  value as FantasyDraftType,
              })
            }
          />
        </SettingsSection>

        <SettingsSection
          icon={<Users size={19} />}
          title="Standalone Roster"
          description="Controls how Fantasy IQ evaluates needs during non-league drafts."
        >
          <CompactNumberInput
            label="QB"
            value={settings.qb_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ qb_slots: value })
            }
          />
          <CompactNumberInput
            label="RB"
            value={settings.rb_slots ?? 2}
            min={0}
            max={6}
            onChange={(value) =>
              onUpdate({ rb_slots: value })
            }
          />
          <CompactNumberInput
            label="WR"
            value={settings.wr_slots ?? 2}
            min={0}
            max={6}
            onChange={(value) =>
              onUpdate({ wr_slots: value })
            }
          />
          <CompactNumberInput
            label="TE"
            value={settings.te_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ te_slots: value })
            }
          />
          <CompactNumberInput
            label="FLEX"
            value={settings.flex_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ flex_slots: value })
            }
          />
          <CompactNumberInput
            label="SUPERFLEX"
            value={settings.superflex_slots ?? 0}
            min={0}
            max={3}
            onChange={(value) =>
              onUpdate({ superflex_slots: value })
            }
          />
          <CompactNumberInput
            label="DST"
            value={settings.dst_slots ?? 1}
            min={0}
            max={3}
            onChange={(value) =>
              onUpdate({ dst_slots: value })
            }
          />
          <CompactNumberInput
            label="Bench"
            value={settings.bench_slots ?? 7}
            min={0}
            max={20}
            onChange={(value) =>
              onUpdate({ bench_slots: value })
            }
          />
          <CompactNumberInput
            label="IR"
            value={settings.ir_slots ?? 0}
            min={0}
            max={10}
            onChange={(value) =>
              onUpdate({ ir_slots: value })
            }
          />
        </SettingsSection>
      </div>

      <div className="border-t border-neutral-200 bg-white/95 px-5 py-4">
        <button
          type="button"
          onClick={onSave}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800"
        >
          <Save size={17} />
          Save Standalone Defaults
        </button>
      </div>
    </div>
  );
}

function LeagueProfileList({
  leagues,
  selectedLeagueId,
  onSelectLeague,
}: {
  leagues: FantasyLeague[];
  selectedLeagueId: number | null;
  onSelectLeague: (leagueId: number) => void;
}) {
  return (
    <aside className="surface overflow-hidden">
      <div className="border-b border-neutral-100 px-5 py-5">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          Saved Leagues
        </p>
        <h2 className="mt-1 text-2xl font-black text-neutral-950">
          Profiles
        </h2>
        <p className="mt-2 text-sm font-semibold leading-6 text-neutral-500">
          Pick the league whose rules you want to edit.
        </p>
      </div>

      <div className="divide-y divide-neutral-100">
        {leagues.map((item) => {
          const isSelected =
            item.id === selectedLeagueId;

          return (
            <button
              key={item.id}
              type="button"
              onClick={() =>
                onSelectLeague(item.id)
              }
              className={[
                "w-full px-5 py-4 text-left transition",
                isSelected
                  ? "bg-red-50"
                  : "bg-white hover:bg-neutral-50",
              ].join(" ")}
            >
              <p className="font-black text-neutral-950">
                {item.name}
              </p>
              <p className="mt-1 text-xs font-bold uppercase tracking-wide text-neutral-500">
                {item.team_count}-Team /{" "}
                {formatScoringFormat(
                  item.scoring_format,
                )}{" "}
                / {formatDraftType(item.draft_type)}
              </p>
            </button>
          );
        })}
      </div>
    </aside>
  );
}

function LeagueSettingsForm({
  league,
  hasChanges,
  isSaving,
  onUpdate,
  onSave,
}: {
  league: FantasyLeagueUpdate;
  hasChanges: boolean;
  isSaving: boolean;
  onUpdate: (
    values: FantasyLeagueUpdate,
  ) => void;
  onSave: () => void;
}) {
  return (
    <div>
      <div className="grid gap-3 border-b border-neutral-100 p-5 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryMetric
          label="League size"
          value={`${league.team_count ?? 12} teams`}
        />
        <SummaryMetric
          label="Scoring"
          value={formatScoringFormat(
            league.scoring_format ?? "ppr",
          )}
        />
        <SummaryMetric
          label="Starting lineup"
          value={`${countStarterSlots(league)} starters`}
        />
        <SummaryMetric
          label="Draft"
          value={`${formatDraftType(league.draft_type ?? "snake")} / ${league.draft_rounds ?? 15} rounds`}
        />
      </div>

      <div className="space-y-6 p-5">
        <SettingsSection
          icon={<Settings2 size={19} />}
          title="League Basics"
          description="Name this profile in a way you will recognize, then match the scoring and league size."
        >
          <TextInput
            label="League profile name"
            helpText="Examples: Home League, Work League, Dynasty League."
            value={league.name ?? ""}
            onChange={(value) =>
              onUpdate({ name: value })
            }
          />
          <NumberInput
            label="Season"
            helpText="The NFL season used for this profile."
            value={league.season ?? 2025}
            min={1999}
            max={2100}
            onChange={(value) =>
              onUpdate({ season: value })
            }
          />
          <NumberInput
            label="Teams in league"
            helpText="Used for draft position, scarcity, and roster analysis."
            value={league.team_count ?? 12}
            min={2}
            max={32}
            onChange={(value) =>
              onUpdate({ team_count: value })
            }
          />
          <SegmentedControl
            label="Scoring format"
            helpText="Use the format your league uses for receptions."
            value={league.scoring_format ?? "ppr"}
            options={[
              {
                label: "Standard",
                value: "standard",
              },
              {
                label: "Half PPR",
                value: "half_ppr",
              },
              {
                label: "PPR",
                value: "ppr",
              },
            ]}
            onChange={(value) =>
              onUpdate({
                scoring_format:
                  value as FantasyScoringFormat,
              })
            }
          />
        </SettingsSection>

        <SettingsSection
          icon={<Users size={19} />}
          title="Starting Lineup"
          description="Set how many starters your league requires at each spot. Bench and IR do not count as starters."
        >
          <CompactNumberInput
            label="QB"
            value={league.qb_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ qb_slots: value })
            }
          />
          <CompactNumberInput
            label="RB"
            value={league.rb_slots ?? 2}
            min={0}
            max={6}
            onChange={(value) =>
              onUpdate({ rb_slots: value })
            }
          />
          <CompactNumberInput
            label="WR"
            value={league.wr_slots ?? 2}
            min={0}
            max={6}
            onChange={(value) =>
              onUpdate({ wr_slots: value })
            }
          />
          <CompactNumberInput
            label="TE"
            value={league.te_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ te_slots: value })
            }
          />
          <CompactNumberInput
            label="FLEX"
            value={league.flex_slots ?? 1}
            min={0}
            max={4}
            onChange={(value) =>
              onUpdate({ flex_slots: value })
            }
          />
          <CompactNumberInput
            label="SUPERFLEX"
            value={league.superflex_slots ?? 0}
            min={0}
            max={3}
            onChange={(value) =>
              onUpdate({ superflex_slots: value })
            }
          />
          <CompactNumberInput
            label="DST"
            value={league.dst_slots ?? 1}
            min={0}
            max={3}
            onChange={(value) =>
              onUpdate({ dst_slots: value })
            }
          />
          <CompactNumberInput
            label="Bench"
            value={league.bench_slots ?? 7}
            min={0}
            max={20}
            onChange={(value) =>
              onUpdate({ bench_slots: value })
            }
          />
          <CompactNumberInput
            label="IR"
            value={league.ir_slots ?? 0}
            min={0}
            max={10}
            onChange={(value) =>
              onUpdate({ ir_slots: value })
            }
          />
        </SettingsSection>

        <SettingsSection
          icon={<SlidersHorizontal size={19} />}
          title="Draft Setup"
          description="These settings drive the Draft Assistant and Draft Simulator."
        >
          <SegmentedControl
            label="Draft order"
            helpText="Snake reverses every round. Linear keeps the same order."
            value={league.draft_type ?? "snake"}
            options={[
              {
                label: "Snake",
                value: "snake",
              },
              {
                label: "Linear",
                value: "linear",
              },
            ]}
            onChange={(value) =>
              onUpdate({
                draft_type:
                  value as FantasyDraftType,
              })
            }
          />
          <NumberInput
            label="Draft rounds"
            helpText="Minimum is starters plus bench."
            value={league.draft_rounds ?? 15}
            min={minimumDraftRounds(league)}
            max={40}
            onChange={(value) =>
              onUpdate({ draft_rounds: value })
            }
          />
        </SettingsSection>

        <details className="rounded-lg border border-neutral-200 bg-neutral-50 p-4">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-black uppercase tracking-wide text-neutral-950">
            Optional Settings
            <ChevronDown
              size={18}
              className="shrink-0 text-neutral-500"
            />
          </summary>
          <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <CheckboxInput
              label="FAAB waivers"
              helpText="Turn this on if your league uses a waiver budget."
              checked={Boolean(league.use_faab)}
              onChange={(checked) =>
                onUpdate({
                  use_faab: checked,
                  faab_budget: checked
                    ? league.faab_budget ?? 100
                    : null,
                })
              }
            />
            <NumberInput
              label="FAAB budget"
              helpText="Leave at 0 when FAAB is off."
              value={league.faab_budget ?? 0}
              min={0}
              max={10000}
              disabled={!league.use_faab}
              onChange={(value) =>
                onUpdate({ faab_budget: value })
              }
            />
            <NumberInput
              label="Playoff teams"
              helpText="Use 0 if you do not want to track this."
              value={
                league.playoff_team_count ?? 0
              }
              min={0}
              max={league.team_count ?? 32}
              onChange={(value) =>
                onUpdate({
                  playoff_team_count:
                    value === 0 ? null : value,
                })
              }
            />
            <NumberInput
              label="Playoff start week"
              helpText="Use 0 if you do not want to track this."
              value={
                league.playoff_start_week ?? 0
              }
              min={0}
              max={18}
              onChange={(value) =>
                onUpdate({
                  playoff_start_week:
                    value === 0 ? null : value,
                })
              }
            />
          </div>
        </details>
      </div>

      <div className="sticky bottom-0 border-t border-neutral-200 bg-white/95 px-5 py-4 backdrop-blur">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm font-semibold text-neutral-500">
            {hasChanges
              ? "You have unsaved league profile changes."
              : "League profile is up to date."}
          </p>
          <button
            type="button"
            onClick={onSave}
            disabled={!hasChanges || isSaving}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400"
          >
            {isSaving ? (
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
            ) : (
              <Save size={17} />
            )}
            Save League Profile
          </button>
        </div>
      </div>
    </div>
  );
}

function SettingsSection({
  icon,
  title,
  description,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <div className="flex items-start gap-3">
        <div className="mt-0.5 rounded-lg bg-neutral-900 p-2 text-white">
          {icon}
        </div>
        <div>
          <h3 className="text-lg font-black text-neutral-950">
            {title}
          </h3>
          <p className="mt-1 text-sm font-semibold leading-6 text-neutral-500">
            {description}
          </p>
        </div>
      </div>
      <div className="mt-4 grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-3">
        {children}
      </div>
    </section>
  );
}

function SummaryMetric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-neutral-50 px-3 py-3">
      <p className="text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
        {label}
      </p>
      <p className="mt-1 font-black text-neutral-950">
        {value}
      </p>
    </div>
  );
}

function TextInput({
  label,
  helpText,
  value,
  onChange,
}: {
  label: string;
  helpText?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block rounded-lg border border-neutral-200 bg-white p-4">
      <span className="block text-sm font-black text-neutral-800">
        {label}
      </span>
      {helpText && (
        <span className="mt-1 block text-xs font-semibold leading-5 text-neutral-500">
          {helpText}
        </span>
      )}
      <input
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
        className="field-control mt-3 px-4 py-3 font-semibold"
      />
    </label>
  );
}

function NumberInput({
  label,
  helpText,
  value,
  min,
  max,
  disabled = false,
  onChange,
}: {
  label: string;
  helpText?: string;
  value: number;
  min: number;
  max: number;
  disabled?: boolean;
  onChange: (value: number) => void;
}) {
  return (
    <label className="block rounded-lg border border-neutral-200 bg-white p-4">
      <span className="block text-sm font-black text-neutral-800">
        {label}
      </span>
      {helpText && (
        <span className="mt-1 block text-xs font-semibold leading-5 text-neutral-500">
          {helpText}
        </span>
      )}
      <input
        type="number"
        min={min}
        max={max}
        value={value}
        disabled={disabled}
        onChange={(event) =>
          onChange(
            clampInteger(
              Number(event.target.value),
              min,
              max,
            ),
          )
        }
        className="field-control mt-3 px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      />
    </label>
  );
}

function CompactNumberInput({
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
    <div className="min-w-0 rounded-lg border border-neutral-200 bg-white p-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="break-words font-black text-neutral-950">
            {label}
          </p>
          <p className="mt-1 text-[0.68rem] font-black uppercase tracking-wide text-neutral-500">
            {label === "Bench" || label === "IR"
              ? "Reserve"
              : "Starter"}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            aria-label={`Decrease ${label}`}
            onClick={() =>
              onChange(
                clampInteger(value - 1, min, max),
              )
            }
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-neutral-200 bg-neutral-50 text-lg font-black text-neutral-900 transition hover:bg-neutral-100"
          >
            -
          </button>
          <input
            aria-label={label}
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
            className="h-9 w-12 rounded-lg border border-neutral-200 text-center font-black text-neutral-950 outline-none focus:border-red-700 focus:ring-2 focus:ring-red-100 sm:w-14"
          />
          <button
            type="button"
            aria-label={`Increase ${label}`}
            onClick={() =>
              onChange(
                clampInteger(value + 1, min, max),
              )
            }
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-neutral-200 bg-neutral-50 text-lg font-black text-neutral-900 transition hover:bg-neutral-100"
          >
            +
          </button>
        </div>
      </div>
    </div>
  );
}

function SegmentedControl({
  label,
  helpText,
  value,
  options,
  onChange,
}: {
  label: string;
  helpText?: string;
  value: string;
  options: Array<{
    label: string;
    value: string;
  }>;
  onChange: (value: string) => void;
}) {
  return (
    <div className="rounded-lg border border-neutral-200 bg-white p-4">
      <p className="text-sm font-black text-neutral-800">
        {label}
      </p>
      {helpText && (
        <p className="mt-1 text-xs font-semibold leading-5 text-neutral-500">
          {helpText}
        </p>
      )}
      <div className="mt-3 grid gap-2">
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            onClick={() =>
              onChange(option.value)
            }
            className={[
              "min-h-10 rounded-lg border px-3 py-2 text-sm font-black transition",
              option.value === value
                ? "border-red-700 bg-red-700 text-white"
                : "border-neutral-200 bg-neutral-50 text-neutral-800 hover:bg-neutral-100",
            ].join(" ")}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function CheckboxInput({
  label,
  helpText,
  checked,
  onChange,
}: {
  label: string;
  helpText?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="flex min-h-[7.5rem] items-start gap-3 rounded-lg border border-neutral-200 bg-white px-4 py-4 text-sm">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) =>
          onChange(event.target.checked)
        }
        className="mt-1"
      />
      <span>
        <span className="block font-black text-neutral-800">
          {label}
        </span>
        {helpText && (
          <span className="mt-1 block text-xs font-semibold leading-5 text-neutral-500">
            {helpText}
          </span>
        )}
      </span>
    </label>
  );
}

function ErrorBanner({
  message,
}: {
  message: string;
}) {
  return (
    <div className="mt-5 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-5 py-4 font-semibold text-red-700 shadow-sm">
      <AlertCircle
        size={18}
        className="mt-0.5 shrink-0"
      />
      <p>{message}</p>
    </div>
  );
}

function toLeagueUpdate(
  league: FantasyLeagueUpdate,
): FantasyLeagueUpdate {
  const normalizedLeague =
    normalizeLeagueDraftRounds(league);

  return {
    name: normalizedLeague.name,
    season: normalizedLeague.season,
    scoring_format: normalizedLeague.scoring_format,
    team_count: normalizedLeague.team_count,
    qb_slots: normalizedLeague.qb_slots,
    rb_slots: normalizedLeague.rb_slots,
    wr_slots: normalizedLeague.wr_slots,
    te_slots: normalizedLeague.te_slots,
    flex_slots: normalizedLeague.flex_slots,
    superflex_slots:
      normalizedLeague.superflex_slots,
    dst_slots: normalizedLeague.dst_slots,
    bench_slots: normalizedLeague.bench_slots,
    ir_slots: normalizedLeague.ir_slots,
    draft_type: normalizedLeague.draft_type,
    draft_rounds: normalizedLeague.draft_rounds,
    use_faab: normalizedLeague.use_faab,
    faab_budget: normalizedLeague.faab_budget,
    playoff_team_count:
      normalizedLeague.playoff_team_count,
    playoff_start_week:
      normalizedLeague.playoff_start_week,
  };
}

function normalizeLeagueDraftRounds(
  league: FantasyLeagueUpdate,
): FantasyLeagueUpdate {
  const minimumRounds = minimumDraftRounds(league);
  const draftRounds = league.draft_rounds ?? minimumRounds;

  return {
    ...league,
    draft_rounds: Math.max(
      draftRounds,
      minimumRounds,
    ),
  };
}

function readPlatformDraftDefaults(): FantasyLeagueUpdate {
  if (typeof window === "undefined") {
    return DEFAULT_PLATFORM_DRAFT_SETTINGS;
  }

  try {
    const rawDefaults = window.localStorage.getItem(
      DRAFT_DEFAULT_SETTINGS_STORAGE_KEY,
    );

    if (!rawDefaults) {
      return DEFAULT_PLATFORM_DRAFT_SETTINGS;
    }

    return normalizeLeagueDraftRounds({
      ...DEFAULT_PLATFORM_DRAFT_SETTINGS,
      ...(JSON.parse(rawDefaults) as FantasyLeagueUpdate),
    });
  } catch {
    return DEFAULT_PLATFORM_DRAFT_SETTINGS;
  }
}

function minimumDraftRounds(
  league: FantasyLeagueUpdate,
) {
  return Math.min(
    countRosterSlots(league),
    40,
  );
}

function countRosterSlots(
  league: FantasyLeagueUpdate,
) {
  return (
    countStarterSlots(league) +
    (league.bench_slots ?? 0)
  );
}

function countStarterSlots(
  league: FantasyLeagueUpdate,
) {
  return (
    (league.qb_slots ?? 0) +
    (league.rb_slots ?? 0) +
    (league.wr_slots ?? 0) +
    (league.te_slots ?? 0) +
    (league.flex_slots ?? 0) +
    (league.superflex_slots ?? 0) +
    (league.dst_slots ?? 0) +
    1
  );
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

function formatDraftType(
  draftType: string,
) {
  return draftType === "linear"
    ? "Linear"
    : "Snake";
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

  return "League settings request failed.";
}

function isAbortError(error: unknown) {
  return (
    error instanceof DOMException &&
    error.name === "AbortError"
  );
}
