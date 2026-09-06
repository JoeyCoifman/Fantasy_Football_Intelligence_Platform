"use client";

/* eslint-disable @next/next/no-img-element */

import { useState } from "react";

import { getTeamMetadata } from "@/lib/teams";

export function FantasyTeamMark({
  name,
  favoriteTeam,
  size = "md",
}: {
  name: string;
  favoriteTeam?: string | null;
  size?: "sm" | "md" | "lg";
}) {
  const [hasImageError, setHasImageError] = useState(false);
  const metadata = getTeamMetadata(favoriteTeam);
  const dimensions = size === "lg" ? 72 : size === "sm" ? 40 : 52;
  const sizeClass =
    size === "lg"
      ? "size-[72px] text-xl"
      : size === "sm"
        ? "size-10 text-xs"
        : "size-[52px] text-sm";
  const initials = name
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div
      className={`flex shrink-0 items-center justify-center overflow-hidden rounded-lg border border-neutral-200 bg-white font-black text-neutral-900 shadow-sm ${sizeClass}`}
      style={{
        borderBottomColor: metadata?.primaryColor,
        borderBottomWidth: metadata ? 4 : 1,
      }}
    >
      {metadata && !hasImageError ? (
        <img
          src={metadata.logoUrl}
          alt={`${metadata.fullName} logo`}
          width={dimensions}
          height={dimensions}
          onError={() => setHasImageError(true)}
          className="h-[78%] w-[78%] object-contain"
        />
      ) : (
        <span>{initials || "TM"}</span>
      )}
    </div>
  );
}
