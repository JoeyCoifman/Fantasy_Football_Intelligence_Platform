"use client";

import {
  Banknote,
  CalendarDays,
  ClipboardList,
  Goal,
  LoaderCircle,
  Save,
  SlidersHorizontal,
  Users,
} from "lucide-react";

import {
  clampInteger,
  countStarterSlots,
  formatDraftType,
  formatScoringFormat,
} from "@/lib/league-format";
import type {
  FantasyDraftType,
  FantasyLeagueUpdate,
  FantasyScoringFormat,
  LeagueDraftOrderType,
  LeagueWaiverPriorityRule,
  LeagueWaiverRule,
} from "@/types/fantasy-team";

export function LeagueSettingsEditor({
  league,
  submitLabel,
  isSaving,
  canEdit = true,
  draftConfigurationLocked = false,
  onUpdate,
  onSubmit,
}: {
  league: FantasyLeagueUpdate;
  submitLabel: string;
  isSaving: boolean;
  canEdit?: boolean;
  draftConfigurationLocked?: boolean;
  onUpdate: (
    values: FantasyLeagueUpdate,
  ) => void;
  onSubmit: () => void;
}) {
  return (
    <div className="surface overflow-hidden">
      <div className="grid gap-3 border-b border-neutral-100 p-5 md:grid-cols-4">
        <SummaryMetric
          label="Teams"
          value={`${league.team_count ?? 12}`}
        />
        <SummaryMetric
          label="Scoring"
          value={formatScoringFormat(
            league.scoring_format ?? "ppr",
          )}
        />
        <SummaryMetric
          label="Starters"
          value={`${countStarterSlots({
            qb_slots: league.qb_slots ?? 1,
            rb_slots: league.rb_slots ?? 2,
            wr_slots: league.wr_slots ?? 2,
            te_slots: league.te_slots ?? 1,
            flex_slots: league.flex_slots ?? 1,
            superflex_slots:
              league.superflex_slots ?? 0,
            dst_slots: league.dst_slots ?? 1,
          })}`}
        />
        <SummaryMetric
          label="Draft"
          value={`${formatDraftType(league.draft_type ?? "snake")} / ${league.draft_rounds ?? 15}`}
        />
      </div>

      <div className="space-y-6 p-5">
        <EditorSection
          icon={<CalendarDays size={18} />}
          title="General"
        >
          <TextInput
            label="League name"
            value={league.name ?? ""}
            disabled={!canEdit}
            onChange={(name) => onUpdate({ name })}
          />
          <NumberInput
            label="Season"
            value={league.season ?? 2026}
            min={1999}
            max={2100}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(season) =>
              onUpdate({ season })
            }
          />
          <NumberInput
            label="Teams"
            value={league.team_count ?? 12}
            min={2}
            max={32}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(team_count) =>
              onUpdate({ team_count })
            }
          />
        </EditorSection>

        <EditorSection
          icon={<SlidersHorizontal size={18} />}
          title="Scoring"
        >
          <SelectInput
            label="Scoring format"
            value={league.scoring_format ?? "ppr"}
            disabled={!canEdit}
            onChange={(scoring_format) =>
              onUpdate({
                scoring_format:
                  scoring_format as FantasyScoringFormat,
                reception_points:
                  scoring_format === "standard"
                    ? 0
                    : scoring_format === "half_ppr"
                      ? 0.5
                      : 1,
              })
            }
          >
            <option value="standard">Standard</option>
            <option value="half_ppr">Half PPR</option>
            <option value="ppr">PPR</option>
          </SelectInput>
          <NumberInput
            label="Reception points"
            value={league.reception_points ?? 1}
            min={0}
            max={3}
            step={0.5}
            disabled={!canEdit}
            onChange={(reception_points) =>
              onUpdate({ reception_points })
            }
          />
          <NumberInput
            label="Pass yards per point"
            value={
              league.passing_yards_per_point ?? 25
            }
            min={1}
            max={100}
            disabled={!canEdit}
            onChange={(passing_yards_per_point) =>
              onUpdate({
                passing_yards_per_point,
              })
            }
          />
          <NumberInput
            label="Pass TD"
            value={league.passing_td_points ?? 4}
            min={0}
            max={10}
            disabled={!canEdit}
            onChange={(passing_td_points) =>
              onUpdate({ passing_td_points })
            }
          />
          <NumberInput
            label="Interception"
            value={league.interception_points ?? -2}
            min={-10}
            max={0}
            disabled={!canEdit}
            onChange={(interception_points) =>
              onUpdate({ interception_points })
            }
          />
          <NumberInput
            label="Rush yards per point"
            value={
              league.rushing_yards_per_point ?? 10
            }
            min={1}
            max={100}
            disabled={!canEdit}
            onChange={(rushing_yards_per_point) =>
              onUpdate({
                rushing_yards_per_point,
              })
            }
          />
          <NumberInput
            label="Rush TD"
            value={league.rushing_td_points ?? 6}
            min={0}
            max={10}
            disabled={!canEdit}
            onChange={(rushing_td_points) =>
              onUpdate({ rushing_td_points })
            }
          />
          <NumberInput
            label="Receiving yards per point"
            value={
              league.receiving_yards_per_point ?? 10
            }
            min={1}
            max={100}
            disabled={!canEdit}
            onChange={(receiving_yards_per_point) =>
              onUpdate({
                receiving_yards_per_point,
              })
            }
          />
          <NumberInput
            label="Receiving TD"
            value={league.receiving_td_points ?? 6}
            min={0}
            max={10}
            disabled={!canEdit}
            onChange={(receiving_td_points) =>
              onUpdate({ receiving_td_points })
            }
          />
        </EditorSection>

        <EditorSection
          icon={<Users size={18} />}
          title="Roster"
        >
          {[
            ["QB", "qb_slots", 0, 4],
            ["RB", "rb_slots", 0, 6],
            ["WR", "wr_slots", 0, 6],
            ["TE", "te_slots", 0, 4],
            ["FLEX", "flex_slots", 0, 4],
            ["SUPERFLEX", "superflex_slots", 0, 3],
            ["DST", "dst_slots", 0, 3],
            ["Bench", "bench_slots", 0, 20],
            ["IR", "ir_slots", 0, 10],
          ].map(([label, field, min, max]) => (
            <NumberInput
              key={field}
              label={String(label)}
              value={
                Number(
                  league[
                    field as keyof FantasyLeagueUpdate
                  ] ?? 0,
                )
              }
              min={Number(min)}
              max={Number(max)}
              disabled={!canEdit || draftConfigurationLocked}
              onChange={(value) =>
                onUpdate({
                  [field]: value,
                } as FantasyLeagueUpdate)
              }
            />
          ))}
        </EditorSection>

        <EditorSection
          icon={<ClipboardList size={18} />}
          title="Commissioner Draft Controls"
        >
          <SelectInput
            label="Draft type"
            value={league.draft_type ?? "snake"}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(draft_type) =>
              onUpdate({
                draft_type:
                  draft_type as FantasyDraftType,
              })
            }
          >
            <option value="snake">Snake</option>
            <option value="linear">Linear</option>
          </SelectInput>
          <DateTimeInput
            label="Draft date"
            value={league.draft_scheduled_at ?? null}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(draft_scheduled_at) =>
              onUpdate({
                draft_scheduled_at,
              })
            }
          />
          <NumberInput
            label="Draft rounds"
            value={league.draft_rounds ?? 15}
            min={1}
            max={40}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(draft_rounds) =>
              onUpdate({ draft_rounds })
            }
          />
          <NumberInput
            label="Clock seconds"
            value={league.draft_pick_seconds ?? 90}
            min={10}
            max={900}
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(draft_pick_seconds) =>
              onUpdate({ draft_pick_seconds })
            }
          />
          <SelectInput
            label="Draft order"
            value={
              league.draft_order_type ??
              "draft_position"
            }
            disabled={!canEdit || draftConfigurationLocked}
            onChange={(draft_order_type) =>
              onUpdate({
                draft_order_type:
                  draft_order_type as LeagueDraftOrderType,
              })
            }
          >
            <option value="draft_position">Joined spots</option>
            <option value="custom">Custom order</option>
          </SelectInput>
          <TextAreaInput
            label="Draft room note"
            value={league.draft_room_note ?? ""}
            disabled={!canEdit}
            onChange={(draft_room_note) =>
              onUpdate({
                draft_room_note:
                  draft_room_note.trim() || null,
              })
            }
          />
        </EditorSection>

        <EditorSection
          icon={<Banknote size={18} />}
          title="Waivers & Trades"
        >
          <SelectInput
            label="Waiver rule"
            value={league.waiver_rule ?? "game_time"}
            disabled={!canEdit}
            onChange={(waiver_rule) =>
              onUpdate({
                waiver_rule:
                  waiver_rule as LeagueWaiverRule,
              })
            }
          >
            <option value="none">No waivers</option>
            <option value="game_time">After game starts</option>
            <option value="weekly">Weekly waivers</option>
            <option value="continuous">Continuous waivers</option>
          </SelectInput>
          <SelectInput
            label="Priority rule"
            value={
              league.waiver_priority_rule ?? "rolling"
            }
            disabled={!canEdit}
            onChange={(waiver_priority_rule) =>
              onUpdate({
                waiver_priority_rule:
                  waiver_priority_rule as LeagueWaiverPriorityRule,
              })
            }
          >
            <option value="rolling">Rolling list</option>
            <option value="reverse_standings">Reverse standings</option>
            <option value="weekly_standings">Reset weekly</option>
            <option value="faab_tiebreaker">FAAB tiebreaker</option>
          </SelectInput>
          <SelectInput
            label="Waiver clear day"
            value={league.waiver_clear_day ?? "wednesday"}
            disabled={!canEdit}
            onChange={(waiver_clear_day) =>
              onUpdate({ waiver_clear_day })
            }
          >
            {[
              "monday",
              "tuesday",
              "wednesday",
              "thursday",
              "friday",
              "saturday",
              "sunday",
            ].map((day) => (
              <option
                key={day}
                value={day}
              >
                {day[0]?.toUpperCase()}
                {day.slice(1)}
              </option>
            ))}
          </SelectInput>
          <TextInput
            label="Waiver clear time"
            value={league.waiver_clear_time ?? "03:00"}
            disabled={!canEdit}
            onChange={(waiver_clear_time) =>
              onUpdate({ waiver_clear_time })
            }
          />
          <CheckboxInput
            label="Use FAAB"
            checked={Boolean(league.use_faab)}
            disabled={!canEdit}
            onChange={(use_faab) =>
              onUpdate({
                use_faab,
                faab_budget: use_faab
                  ? league.faab_budget ?? 100
                  : null,
              })
            }
          />
          <NumberInput
            label="FAAB budget"
            value={league.faab_budget ?? 0}
            min={0}
            max={10000}
            disabled={!canEdit || !league.use_faab}
            onChange={(faab_budget) =>
              onUpdate({ faab_budget })
            }
          />
          <CheckboxInput
            label="Allow $0 FAAB bids"
            checked={Boolean(
              league.allow_zero_faab_bids ?? true,
            )}
            disabled={!canEdit || !league.use_faab}
            onChange={(allow_zero_faab_bids) =>
              onUpdate({ allow_zero_faab_bids })
            }
          />
          <NumberInput
            label="Dropped player waiver days"
            value={league.dropped_player_waiver_days ?? 2}
            min={0}
            max={7}
            disabled={!canEdit}
            onChange={(dropped_player_waiver_days) =>
              onUpdate({ dropped_player_waiver_days })
            }
          />
          <NumberInput
            label="Trade review hours"
            value={league.trade_review_hours ?? 48}
            min={0}
            max={168}
            disabled={!canEdit}
            onChange={(trade_review_hours) =>
              onUpdate({ trade_review_hours })
            }
          />
          <NumberInput
            label="Trade deadline week"
            value={league.trade_deadline_week ?? 12}
            min={1}
            max={18}
            disabled={!canEdit}
            onChange={(trade_deadline_week) =>
              onUpdate({ trade_deadline_week })
            }
          />
        </EditorSection>

        <EditorSection
          icon={<Goal size={18} />}
          title="Playoffs"
        >
          <NumberInput
            label="Playoff teams"
            value={league.playoff_team_count ?? 0}
            min={0}
            max={league.team_count ?? 32}
            disabled={!canEdit}
            onChange={(value) =>
              onUpdate({
                playoff_team_count:
                  value === 0 ? null : value,
              })
            }
          />
          <NumberInput
            label="Playoff start week"
            value={league.playoff_start_week ?? 0}
            min={0}
            max={18}
            disabled={!canEdit}
            onChange={(value) =>
              onUpdate({
                playoff_start_week:
                  value === 0 ? null : value,
              })
            }
          />
        </EditorSection>

        <EditorSection
          icon={<SlidersHorizontal size={18} />}
          title="Commissioner Office"
        >
          <TextAreaInput
            label="Commissioner note"
            value={league.commissioner_note ?? ""}
            disabled={!canEdit}
            onChange={(commissioner_note) =>
              onUpdate({
                commissioner_note:
                  commissioner_note.trim() || null,
              })
            }
          />
        </EditorSection>
      </div>

      <div className="border-t border-neutral-200 bg-white px-5 py-4">
        <button
          type="button"
          onClick={onSubmit}
          disabled={isSaving || !canEdit}
          className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:cursor-not-allowed disabled:bg-neutral-400 sm:w-auto"
        >
          {isSaving ? (
            <LoaderCircle
              size={17}
              className="animate-spin"
            />
          ) : (
            <Save size={17} />
          )}
          {submitLabel}
        </button>
      </div>
    </div>
  );
}

function DateTimeInput({
  label,
  value,
  disabled = false,
  onChange,
}: {
  label: string;
  value: string | null;
  disabled?: boolean;
  onChange: (value: string | null) => void;
}) {
  return (
    <label className="block">
      <span className="text-sm font-black text-neutral-700">
        {label}
      </span>
      <input
        type="datetime-local"
        value={toDateTimeLocalValue(value)}
        disabled={disabled}
        onChange={(event) =>
          onChange(
            event.target.value
              ? new Date(event.target.value).toISOString()
              : null,
          )
        }
        className="field-control mt-2 px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      />
    </label>
  );
}

function EditorSection({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-neutral-900 p-2 text-white">
          {icon}
        </div>
        <h2 className="text-xl font-black text-neutral-950">
          {title}
        </h2>
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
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
  value,
  disabled = false,
  onChange,
}: {
  label: string;
  value: string;
  disabled?: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block">
      <span className="text-sm font-black text-neutral-700">
        {label}
      </span>
      <input
        value={value}
        disabled={disabled}
        onChange={(event) =>
          onChange(event.target.value)
        }
        className="field-control mt-2 px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      />
    </label>
  );
}

function SelectInput({
  label,
  value,
  disabled = false,
  onChange,
  children,
}: {
  label: string;
  value: string;
  disabled?: boolean;
  onChange: (value: string) => void;
  children: React.ReactNode;
}) {
  return (
    <label className="block">
      <span className="text-sm font-black text-neutral-700">
        {label}
      </span>
      <select
        value={value}
        disabled={disabled}
        onChange={(event) =>
          onChange(event.target.value)
        }
        className="field-control mt-2 px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      >
        {children}
      </select>
    </label>
  );
}

function NumberInput({
  label,
  value,
  min,
  max,
  step = 1,
  disabled = false,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  disabled?: boolean;
  onChange: (value: number) => void;
}) {
  return (
    <label className="block">
      <span className="text-sm font-black text-neutral-700">
        {label}
      </span>
      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(event) => {
          const rawValue = Number(
            event.target.value,
          );
          onChange(
            step === 1
              ? clampInteger(rawValue, min, max)
              : Math.min(
                  max,
                  Math.max(min, rawValue),
                ),
          );
        }}
        className="field-control mt-2 px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      />
    </label>
  );
}

function TextAreaInput({
  label,
  value,
  disabled = false,
  onChange,
}: {
  label: string;
  value: string;
  disabled?: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block sm:col-span-2 xl:col-span-3">
      <span className="text-sm font-black text-neutral-700">
        {label}
      </span>
      <textarea
        value={value}
        disabled={disabled}
        onChange={(event) =>
          onChange(event.target.value)
        }
        rows={4}
        className="field-control mt-2 resize-y px-4 py-3 font-semibold disabled:bg-neutral-100 disabled:text-neutral-500"
      />
    </label>
  );
}

function toDateTimeLocalValue(
  value: string | null,
) {
  if (!value) {
    return "";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }

  const offsetMs =
    date.getTimezoneOffset() * 60 * 1000;
  return new Date(date.getTime() - offsetMs)
    .toISOString()
    .slice(0, 16);
}

function CheckboxInput({
  label,
  checked,
  disabled = false,
  onChange,
}: {
  label: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="flex min-h-12 items-center gap-3 rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 font-black text-neutral-800">
      <input
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={(event) =>
          onChange(event.target.checked)
        }
      />
      {label}
    </label>
  );
}
