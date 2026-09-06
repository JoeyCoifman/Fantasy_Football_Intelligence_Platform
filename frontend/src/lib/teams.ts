export type TeamMetadata = {
  abbreviation: string;
  aliases: string[];
  city: string;
  nickname: string;
  fullName: string;
  primaryColor: string;
  secondaryColor: string;
  contrastColor: string;
  logoUrl: string;
};

const ESPN_LOGO_BASE_URL = "https://a.espncdn.com/i/teamlogos/nfl/500";

const TEAM_DATA: TeamMetadata[] = [
  ["ARI", "Arizona", "Cardinals", "#97233F", "#000000"],
  ["ATL", "Atlanta", "Falcons", "#A71930", "#000000"],
  ["BAL", "Baltimore", "Ravens", "#241773", "#9E7C0C"],
  ["BUF", "Buffalo", "Bills", "#00338D", "#C60C30"],
  ["CAR", "Carolina", "Panthers", "#0085CA", "#000000"],
  ["CHI", "Chicago", "Bears", "#0B162A", "#E64100"],
  ["CIN", "Cincinnati", "Bengals", "#FB4F14", "#000000"],
  ["CLE", "Cleveland", "Browns", "#FF3C00", "#311D00"],
  ["DAL", "Dallas", "Cowboys", "#002244", "#B0B7BC"],
  ["DEN", "Denver", "Broncos", "#002244", "#FB4F14"],
  ["DET", "Detroit", "Lions", "#0076B6", "#B0B7BC"],
  ["GB", "Green Bay", "Packers", "#203731", "#FFB612"],
  ["HOU", "Houston", "Texans", "#03202F", "#A71930"],
  ["IND", "Indianapolis", "Colts", "#002C5F", "#A5ACAF"],
  ["JAX", "Jacksonville", "Jaguars", "#006778", "#000000"],
  ["KC", "Kansas City", "Chiefs", "#E31837", "#FFB612"],
  ["LV", "Las Vegas", "Raiders", "#000000", "#A5ACAF"],
  ["LAC", "Los Angeles", "Chargers", "#007BC7", "#FFC20E"],
  ["LAR", "Los Angeles", "Rams", "#003594", "#FFD100"],
  ["MIA", "Miami", "Dolphins", "#008E97", "#F58220"],
  ["MIN", "Minnesota", "Vikings", "#4F2683", "#FFC62F"],
  ["NE", "New England", "Patriots", "#002244", "#C60C30"],
  ["NO", "New Orleans", "Saints", "#D3BC8D", "#000000"],
  ["NYG", "New York", "Giants", "#0B2265", "#A71930"],
  ["NYJ", "New York", "Jets", "#003F2D", "#000000"],
  ["PHI", "Philadelphia", "Eagles", "#004C54", "#A5ACAF"],
  ["PIT", "Pittsburgh", "Steelers", "#000000", "#FFB612"],
  ["SEA", "Seattle", "Seahawks", "#002244", "#69BE28"],
  ["SF", "San Francisco", "49ers", "#AA0000", "#B3995D"],
  ["TB", "Tampa Bay", "Buccaneers", "#A71930", "#322F2B"],
  ["TEN", "Tennessee", "Titans", "#4495D2", "#D50A0A"],
  ["WAS", "Washington", "Commanders", "#5A1414", "#FFB612"],
].map(([abbreviation, city, nickname, primaryColor, secondaryColor]) => ({
  abbreviation,
  aliases: [],
  city,
  nickname,
  fullName: `${city} ${nickname}`,
  primaryColor,
  secondaryColor,
  contrastColor: "#ffffff",
  logoUrl: `${ESPN_LOGO_BASE_URL}/${abbreviation.toLowerCase()}.png`,
}));

const TEAM_ALIASES: Record<string, string> = {
  JAC: "JAX",
  LA: "LAR",
  OAK: "LV",
  SD: "LAC",
  STL: "LAR",
};

const teamsByAbbreviation = new Map(
  TEAM_DATA.map((team) => [team.abbreviation, team]),
);

export function normalizeTeamAbbreviation(team: string | null | undefined) {
  if (!team) {
    return null;
  }

  const normalized = team.trim().toUpperCase();

  return TEAM_ALIASES[normalized] ?? normalized;
}

export function getTeamMetadata(team: string | null | undefined) {
  const normalized = normalizeTeamAbbreviation(team);

  if (!normalized) {
    return null;
  }

  return teamsByAbbreviation.get(normalized) ?? null;
}

export function getTeamDisplayName(team: string | null | undefined) {
  return getTeamMetadata(team)?.fullName ?? team ?? "Team Unavailable";
}

export function getTeamNickname(team: string | null | undefined) {
  return getTeamMetadata(team)?.nickname ?? team ?? "Team";
}

export function listNflTeams() {
  return TEAM_DATA;
}
