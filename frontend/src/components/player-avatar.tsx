"use client";

/* eslint-disable @next/next/no-img-element */

import { useState } from "react";

type PlayerAvatarProps = {
  name: string;
  headshot: string | null;
  size?: "sm" | "md" | "lg";
};

function getInitials(name: string) {
  return name
    .split(" ")
    .filter(Boolean)
    .map((namePart) => namePart[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export default function PlayerAvatar({
  name,
  headshot,
  size = "md",
}: PlayerAvatarProps) {
  const [hasImageError, setHasImageError] = useState(false);
  const imageSrc = headshot && !hasImageError ? headshot : null;
  const sizeClassName =
    size === "lg"
      ? "h-28 w-28 text-3xl ring-4 ring-red-700"
      : size === "sm"
        ? "h-10 w-10 text-sm ring-1 ring-neutral-100"
        : "h-16 w-16 text-lg ring-2 ring-neutral-100";
  const imageSize = size === "lg" ? 112 : size === "sm" ? 40 : 64;

  return (
    <div
      className={[
        "flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-neutral-950 font-bold text-white",
        sizeClassName,
      ].join(" ")}
    >
      {imageSrc ? (
        <img
          src={imageSrc}
          alt={name}
          width={imageSize}
          height={imageSize}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setHasImageError(true)}
          className="h-full w-full object-cover"
        />
      ) : (
        <span>{getInitials(name) || "?"}</span>
      )}
    </div>
  );
}
