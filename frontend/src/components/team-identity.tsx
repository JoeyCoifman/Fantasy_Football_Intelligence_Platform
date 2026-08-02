"use client";

/* eslint-disable @next/next/no-img-element */

import { useState } from "react";
import {
  getTeamDisplayName,
  getTeamMetadata,
  getTeamNickname,
  normalizeTeamAbbreviation,
} from "@/lib/teams";

type TeamLogoSize = "sm" | "md" | "lg";

const LOGO_SIZE_CLASSES: Record<TeamLogoSize, string> = {
  sm: "h-8 w-8 text-[10px]",
  md: "h-11 w-11 text-xs",
  lg: "h-16 w-16 text-sm",
};

export function TeamLogo({
  team,
  size = "md",
}: {
  team: string | null | undefined;
  size?: TeamLogoSize;
}) {
  const [hasImageError, setHasImageError] = useState(false);
  const metadata = getTeamMetadata(team);
  const abbreviation = normalizeTeamAbbreviation(team) ?? "NFL";
  const logoUrl = metadata && !hasImageError ? metadata.logoUrl : null;

  return (
    <div
      className={[
        "flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-neutral-200 bg-white font-black text-neutral-950 shadow-sm",
        LOGO_SIZE_CLASSES[size],
      ].join(" ")}
      style={{
        borderColor: metadata?.secondaryColor,
      }}
      aria-label={getTeamDisplayName(team)}
    >
      {logoUrl ? (
        <img
          src={logoUrl}
          alt={getTeamDisplayName(team)}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setHasImageError(true)}
          className="h-full w-full object-contain p-1"
        />
      ) : (
        abbreviation
      )}
    </div>
  );
}

export function TeamBadge({
  team,
  showName = false,
}: {
  team: string | null | undefined;
  showName?: boolean;
}) {
  const metadata = getTeamMetadata(team);
  const abbreviation = normalizeTeamAbbreviation(team) ?? "NFL";

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-black text-white shadow-sm"
      style={{
        backgroundColor: metadata?.primaryColor ?? "#171717",
        color: metadata?.contrastColor ?? "#ffffff",
      }}
    >
      <span>{abbreviation}</span>
      {showName && (
        <span className="hidden sm:inline">
          {metadata?.nickname ?? getTeamNickname(team)}
        </span>
      )}
    </span>
  );
}

export function TeamIdentity({
  team,
  label,
  align = "left",
  logoSize = "md",
}: {
  team: string | null | undefined;
  label?: string;
  align?: "left" | "right";
  logoSize?: TeamLogoSize;
}) {
  const abbreviation = normalizeTeamAbbreviation(team) ?? "NFL";
  const fullName = getTeamDisplayName(team);

  return (
    <div
      className={[
        "flex items-center gap-3",
        align === "right" ? "flex-row-reverse text-right" : "",
      ].join(" ")}
    >
      <TeamLogo team={team} size={logoSize} />

      <div className="min-w-0">
        {label && (
          <p className="text-xs font-black uppercase tracking-wider text-neutral-500">
            {label}
          </p>
        )}

        <p className="truncate font-black text-neutral-950">
          {fullName}
        </p>

        <p className="mt-0.5 text-xs font-semibold uppercase tracking-wide text-neutral-500">
          {abbreviation}
        </p>
      </div>
    </div>
  );
}
