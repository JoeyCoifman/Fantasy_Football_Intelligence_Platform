import {
  AlertCircle,
  Brain,
  CheckCircle2,
  Clock3,
  HelpCircle,
  XCircle,
} from "lucide-react";

import type { AIAdvisorResponse } from "@/types/ai-advisor";
import type { PlayerContextResponse } from "@/types/context-engine";
import {
  cleanAIText,
  cleanAITextList,
} from "@/lib/ai-display";

type AIAnalysisCardProps = {
  title?: string;
  analysis: AIAdvisorResponse | null;
  isLoading?: boolean;
  unavailableMessage?: string;
  context?: PlayerContextResponse | null;
};

export function AIAnalysisCard({
  title = "Fantasy IQ AI Take",
  analysis,
  isLoading = false,
  unavailableMessage = "AI context unavailable. Deterministic recommendation still active.",
  context,
}: AIAnalysisCardProps) {
  if (isLoading) {
    return (
      <section className="surface p-5">
        <AIHeader title={title} />
        <div className="mt-4 space-y-3">
          <div className="h-4 w-2/3 animate-pulse rounded bg-neutral-200" />
          <div className="h-4 w-full animate-pulse rounded bg-neutral-200" />
          <div className="h-4 w-5/6 animate-pulse rounded bg-neutral-200" />
        </div>
        <p className="mt-4 text-sm font-semibold text-neutral-500">
          Analyzing context...
        </p>
      </section>
    );
  }

  if (!analysis) {
    return (
      <section className="surface p-5">
        <AIHeader title={title} />
        <div className="mt-4 flex items-start gap-3 rounded-lg border border-neutral-200 bg-neutral-50 p-4 text-sm font-semibold text-neutral-600">
          <AlertCircle
            size={18}
            className="mt-0.5 shrink-0 text-neutral-500"
          />
          <p>{unavailableMessage}</p>
        </div>
        {context && (
          <ContextIndicatorList context={context} />
        )}
      </section>
    );
  }

  const { result } = analysis;
  const summary = cleanAIText(result.summary);
  const keyReasons = cleanAITextList(
    result.key_reasons,
  );
  const risks = cleanAITextList(result.risks);
  const contextThatMattered = cleanAITextList(
    result.context_that_mattered,
  );

  return (
    <section className="surface p-5">
      <AIHeader title={title} />

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <AgreementBadge
          agreement={
            analysis.decision_metadata
              ?.ai_agreement ??
            result.agreement_with_algorithm
          }
          overrideApplied={
            analysis.decision_metadata
              ?.ai_override_applied ?? false
          }
        />
        <ConfidenceBadge
          confidence={result.confidence}
        />
        {analysis.processing_time_seconds !== null && (
          <span className="inline-flex items-center gap-1 rounded-lg bg-neutral-100 px-2.5 py-1 text-xs font-black uppercase tracking-wide text-neutral-600">
            <Clock3 size={13} />
            {analysis.processing_time_seconds.toFixed(
              1,
            )}
            s
          </span>
        )}
      </div>

      <p className="mt-4 text-sm font-black uppercase tracking-wide text-neutral-950">
        {cleanAIText(result.decision)}
      </p>
      <p className="mt-2 text-sm leading-6 text-neutral-600">
        {summary}
      </p>

      <ReasonList
        title="Key Reasons"
        items={keyReasons}
      />

      <ReasonList
        title="Risks"
        items={risks}
        tone="risk"
      />

      <ReasonList
        title="Context Used"
        items={contextThatMattered}
      />

      {context && (
        <ContextIndicatorList context={context} />
      )}
    </section>
  );
}

function AIHeader({
  title,
}: {
  title: string;
}) {
  return (
    <div className="flex items-center gap-3">
      <div className="rounded-lg bg-neutral-900 p-2 text-white">
        <Brain size={18} />
      </div>
      <h2 className="text-lg font-black text-neutral-950">
        {title}
      </h2>
    </div>
  );
}

function AgreementBadge({
  agreement,
  overrideApplied,
}: {
  agreement: AIAdvisorResponse["result"]["agreement_with_algorithm"];
  overrideApplied: boolean;
}) {
  if (overrideApplied) {
    return (
      <span className="inline-flex items-center gap-1 rounded-lg bg-red-50 px-2.5 py-1 text-xs font-black uppercase tracking-wide text-red-700">
        <XCircle size={13} />
        AI override
      </span>
    );
  }

  const details = {
    agree: {
      label: "AI agrees",
      className: "bg-emerald-50 text-emerald-700",
      icon: CheckCircle2,
    },
    disagree: {
      label: "AI sees a different outcome",
      className: "bg-red-50 text-red-700",
      icon: XCircle,
    },
    uncertain: {
      label: "AI uncertain",
      className: "bg-amber-50 text-amber-700",
      icon: HelpCircle,
    },
    not_applicable: {
      label: "Context only",
      className: "bg-neutral-100 text-neutral-600",
      icon: Brain,
    },
  }[agreement];

  const Icon = details.icon;

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-black uppercase tracking-wide ${details.className}`}
    >
      <Icon size={13} />
      {details.label}
    </span>
  );
}

function ConfidenceBadge({
  confidence,
}: {
  confidence: number;
}) {
  const percent = Math.round(
    Math.min(
      1,
      Math.max(0, confidence),
    ) * 100,
  );

  return (
    <span className="rounded-lg bg-neutral-900 px-2.5 py-1 text-xs font-black uppercase tracking-wide text-white">
      Confidence {percent}%
    </span>
  );
}

function ReasonList({
  title,
  items,
  tone = "default",
}: {
  title: string;
  items: string[];
  tone?: "default" | "risk";
}) {
  if (items.length === 0) {
    return null;
  }

  return (
    <div className="mt-4">
      <h3 className="text-xs font-black uppercase tracking-wide text-neutral-500">
        {title}
      </h3>
      <ul className="mt-2 space-y-2">
        {items.slice(0, 4).map((item) => (
          <li
            key={item}
            className="flex items-start gap-2 text-sm leading-6 text-neutral-700"
          >
            <span
              className={[
                "mt-2 h-1.5 w-1.5 shrink-0 rounded-full",
                tone === "risk"
                  ? "bg-amber-600"
                  : "bg-red-700",
              ].join(" ")}
            />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ContextIndicatorList({
  context,
}: {
  context: PlayerContextResponse;
}) {
  const indicators =
    buildContextIndicators(context);

  if (indicators.length === 0) {
    return null;
  }

  return (
    <div className="mt-4 flex flex-wrap gap-2">
      {indicators.map((indicator) => (
        <span
          key={indicator}
          className="rounded-lg bg-neutral-100 px-2.5 py-1 text-xs font-black uppercase tracking-wide text-neutral-700"
        >
          {indicator}
        </span>
      ))}
    </div>
  );
}

function buildContextIndicators(
  context: PlayerContextResponse,
) {
  const indicators: string[] = [];

  if (context.game.is_bye_week) {
    indicators.push(`Bye Week ${context.week}`);
  } else if (context.game.opponent) {
    indicators.push(
      `${formatHomeAway(
        context.game.home_away,
      )} ${context.game.opponent}`,
    );
  }

  const matchupRating =
    context.defensive_matchup.matchup_rating;
  if (
    matchupRating !== "unknown" &&
    matchupRating !== "neutral"
  ) {
    indicators.push(
      `${formatTitle(matchupRating)} Matchup`,
    );
  }

  if (
    context.usage.fantasy_trend !==
    "insufficient_data"
  ) {
    indicators.push(
      `Production ${formatTrend(
        context.usage.fantasy_trend,
      )}`,
    );
  }

  if (
    context.usage.workload_trend !==
    "insufficient_data"
  ) {
    indicators.push(
      `Workload ${formatTrend(
        context.usage.workload_trend,
      )}`,
    );
  }

  if (
    context.weather.impact &&
    !["neutral", "indoor", "unknown"].includes(
      context.weather.impact,
    )
  ) {
    indicators.push(
      formatTitle(context.weather.impact),
    );
  }

  return indicators.slice(0, 5);
}

function formatHomeAway(
  homeAway: PlayerContextResponse["game"]["home_away"],
) {
  if (homeAway === "home") {
    return "vs";
  }

  if (homeAway === "away") {
    return "at";
  }

  return "vs";
}

function formatTrend(
  trend: string,
) {
  if (trend === "up") {
    return "Trending Up";
  }

  if (trend === "down") {
    return "Trending Down";
  }

  return "Stable";
}

function formatTitle(value: string) {
  return value
    .split("_")
    .filter(Boolean)
    .map(
      (word) =>
        `${word[0]?.toUpperCase() ?? ""}${word.slice(1)}`,
    )
    .join(" ");
}
