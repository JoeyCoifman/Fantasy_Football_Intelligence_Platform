export function formatAvailability(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "") {
    return "Unavailable";
  }

  return value.toString();
}

export function toTitleCase(value: string) {
  return value
    .replaceAll("_", " ")
    .split(" ")
    .filter(Boolean)
    .map(
      (word) =>
        word.charAt(0).toUpperCase() +
        word.slice(1).toLowerCase(),
    )
    .join(" ");
}

export function formatSurface(value: string | null | undefined) {
  if (!value) {
    return "Surface Unavailable";
  }

  const normalized = value.trim().toLowerCase();

  if (normalized === "fieldturf") {
    return "FieldTurf";
  }

  if (normalized === "matrixturf") {
    return "Matrix Turf";
  }

  if (normalized === "sportturf") {
    return "SportTurf";
  }

  return toTitleCase(value);
}

export function formatGameType(gameType: string | null | undefined) {
  const labels: Record<string, string> = {
    PRE: "Preseason",
    REG: "Regular Season",
    POST: "Postseason",
    WC: "Wild Card",
    DIV: "Divisional Round",
    CON: "Conference Championship",
    SB: "Super Bowl",
  };

  if (!gameType) {
    return "Game";
  }

  return labels[gameType] ?? toTitleCase(gameType);
}

export function formatWeek(gameType: string | null | undefined, week: number) {
  if (gameType === "PRE" && week === 0) {
    return "Hall of Fame";
  }

  return `Week ${week}`;
}

export function formatDate(date: string | null | undefined) {
  if (!date) {
    return "Date TBD";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${date}T12:00:00`));
}

export function formatLongDate(date: string | null | undefined) {
  if (!date) {
    return "Date TBD";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${date}T12:00:00`));
}

export function formatTime(time: string | null | undefined) {
  if (!time) {
    return "Time TBD";
  }

  const [hours, minutes] = time.split(":").map(Number);
  const gameTime = new Date();
  gameTime.setHours(hours, minutes, 0, 0);

  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(gameTime);
}

export function formatWholeNumber(value: number | null | undefined) {
  return (value ?? 0).toLocaleString("en-US", {
    maximumFractionDigits: 0,
  });
}

export function formatDecimal(value: number | null | undefined) {
  if (value === null || value === undefined) {
    return "-";
  }

  return value.toFixed(2);
}

export function formatPercentage(value: number | null | undefined) {
  if (value === null || value === undefined) {
    return "-";
  }

  return `${(value * 100).toFixed(1)}%`;
}
