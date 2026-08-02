"use client";

import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import {
  BarChart3,
  ChevronDown,
  LoaderCircle,
  RotateCcw,
} from "lucide-react";

type LeaderCategory =
  | "fantasy"
  | "passing"
  | "rushing"
  | "receiving"
  | "weekly";

type Team = {
  team_abbr: string;
  team_name: string;
};

type FantasyLeader = {
  rank: number;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  games_played: number;
  total_fantasy_points: number;
  fantasy_points_per_game: number;
};

type PassingLeader = {
  rank: number;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  games_played?: number;
  attempts: number;
  completions: number;
  passing_yards: number;
  passing_touchdowns: number;
  interceptions: number;
  completion_percentage: number;
  passing_fantasy_points?: number | null;
};

type RushingLeader = {
  rank: number;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  games_played?: number;
  carries: number;
  rushing_yards: number;
  rushing_touchdowns: number;
  yards_per_carry: number;
};

type ReceivingLeader = {
  rank: number;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  games_played?: number;
  targets: number;
  receptions: number;
  receiving_yards: number;
  receiving_touchdowns: number;
  catch_percentage: number;
  yards_per_reception: number;
};

type WeeklyLeader = {
  rank: number;
  player_id: string;
  display_name: string;
  position: string | null;
  team: string | null;
  week: number;
  fantasy_points: number;
};

type LeaderRecord =
  | FantasyLeader
  | PassingLeader
  | RushingLeader
  | ReceivingLeader
  | WeeklyLeader;

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
const ACTIVE_SEASON = 2025;

const categories: {
  value: LeaderCategory;
  label: string;
}[] = [
  { value: "fantasy", label: "Fantasy" },
  { value: "passing", label: "Passing" },
  { value: "rushing", label: "Rushing" },
  { value: "receiving", label: "Receiving" },
  { value: "weekly", label: "Weekly" },
];

const FANTASY_POSITIONS = ["QB", "RB", "WR", "TE", "K"];

export default function LeadersPage() {
  const [category, setCategory] =
    useState<LeaderCategory>("fantasy");

  const [leaders, setLeaders] = useState<LeaderRecord[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);

  const [selectedTeam, setSelectedTeam] = useState("");
  const [selectedPosition, setSelectedPosition] = useState("");
  const [selectedWeek, setSelectedWeek] = useState("1");
  const [scoringFormat, setScoringFormat] = useState("ppr");

  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingTeams, setIsLoadingTeams] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadTeams() {
      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        setIsLoadingTeams(false);
        return;
      }

      try {
        const response = await fetch(`${API_BASE_URL}/teams`);

        if (!response.ok) {
          throw new Error(
            `Team request failed with status ${response.status}.`,
          );
        }

        const data: Team[] = await response.json();

        const sortedTeams = [...data].sort((firstTeam, secondTeam) =>
          firstTeam.team_name.localeCompare(secondTeam.team_name),
        );

        setTeams(sortedTeams);
      } catch (requestError) {
        console.error(requestError);
        setError("The team filter could not be loaded.");
      } finally {
        setIsLoadingTeams(false);
      }
    }

    loadTeams();
  }, []);

  useEffect(() => {
    async function loadLeaders() {
      if (!API_BASE_URL) {
        setError("The frontend API address is not configured.");
        setIsLoading(false);
        return;
      }

      setIsLoading(true);
      setError("");

      try {
        const parameters = new URLSearchParams({
          season: ACTIVE_SEASON.toString(),
          season_type: "REG",
          limit: "50",
        });

        if (selectedTeam) {
          parameters.set("team", selectedTeam);
        }

        if (
          selectedPosition &&
          ["fantasy", "rushing", "receiving", "weekly"].includes(
            category,
          )
        ) {
          parameters.set("position", selectedPosition);
        }

        if (category === "fantasy" || category === "weekly") {
          parameters.set("scoring_format", scoringFormat);
        }

        if (category === "fantasy") {
          parameters.set("minimum_games", "1");
        }

        if (category === "passing") {
          parameters.set("minimum_attempts", "1");
        }

        if (category === "rushing") {
          parameters.set("minimum_carries", "1");
        }

        if (category === "receiving") {
          parameters.set("minimum_targets", "1");
        }

        if (category === "weekly") {
          parameters.set("week", selectedWeek);
        }

        const response = await fetch(
          `${API_BASE_URL}/leaders/${category}?${parameters.toString()}`,
        );

        if (!response.ok) {
          throw new Error(
            `Leaderboard request failed with status ${response.status}.`,
          );
        }

        const data: LeaderRecord[] = await response.json();
        setLeaders(data);
      } catch (requestError) {
        console.error(requestError);
        setLeaders([]);
        setError(
          "Leaderboard data could not be loaded. Make sure FastAPI is running.",
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadLeaders();
  }, [
    category,
    selectedTeam,
    selectedPosition,
    selectedWeek,
    scoringFormat,
  ]);

  function changeCategory(nextCategory: LeaderCategory) {
    setCategory(nextCategory);
    setLeaders([]);

    if (nextCategory === "passing") {
      setSelectedPosition("");
    }
  }

  function resetFilters() {
    setSelectedTeam("");
    setSelectedPosition("");
    setSelectedWeek("1");
    setScoringFormat("ppr");
  }

  return (
    <section className="mx-auto max-w-7xl">
      <div className="border-b-4 border-neutral-950 bg-white px-5 py-4 shadow-sm">
        <p className="text-xs font-black uppercase tracking-wider text-red-700">
          NFL Analytics
        </p>

        <h1 className="mt-1 text-3xl font-black tracking-tight text-neutral-950">
          League Leaders
        </h1>

        <p className="mt-1 text-sm text-neutral-600">
          Explore the top fantasy, passing, rushing, receiving, and
          weekly performances.
        </p>
      </div>

      <div className="mt-4 overflow-x-auto">
        <div className="inline-flex min-w-full gap-2 border border-neutral-200 bg-white p-2 shadow-sm sm:min-w-0">
          {categories.map((leaderCategory) => (
            <button
              key={leaderCategory.value}
              type="button"
              onClick={() => changeCategory(leaderCategory.value)}
              className={[
                "whitespace-nowrap rounded-sm px-5 py-3 text-sm font-black uppercase transition",
                category === leaderCategory.value
                  ? "bg-red-700 text-white"
                  : "text-neutral-600 hover:bg-neutral-100 hover:text-neutral-950",
              ].join(" ")}
            >
              {leaderCategory.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 border border-neutral-200 bg-white p-5 shadow-sm">
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <FilterSelect
            label="Team"
            value={selectedTeam}
            disabled={isLoadingTeams}
            onChange={setSelectedTeam}
          >
            <option value="">
              {isLoadingTeams ? "Loading teams..." : "All teams"}
            </option>

            {teams.map((team) => (
              <option key={team.team_abbr} value={team.team_abbr}>
                {team.team_name}
              </option>
            ))}
          </FilterSelect>

          {category !== "passing" && (
            <FilterSelect
              label="Position"
              value={selectedPosition}
              onChange={setSelectedPosition}
            >
              <option value="">All positions</option>

              {FANTASY_POSITIONS.map((position) => (
                <option key={position} value={position}>
                  {position}
                </option>
              ))}
            </FilterSelect>
          )}

          {(category === "fantasy" || category === "weekly") && (
            <FilterSelect
              label="Scoring format"
              value={scoringFormat}
              onChange={setScoringFormat}
            >
              <option value="ppr">PPR</option>
              <option value="standard">Standard</option>
            </FilterSelect>
          )}

          {category === "weekly" && (
            <FilterSelect
              label="Week"
              value={selectedWeek}
              onChange={setSelectedWeek}
            >
              {Array.from({ length: 18 }, (_, index) => index + 1).map(
                (week) => (
                  <option key={week} value={week.toString()}>
                    Week {week}
                  </option>
                ),
              )}
            </FilterSelect>
          )}
        </div>

        <button
          type="button"
          onClick={resetFilters}
          className="mt-5 inline-flex items-center gap-2 rounded-sm border border-neutral-300 bg-white px-4 py-2 text-sm font-black uppercase text-neutral-700 transition hover:bg-neutral-100"
        >
          <RotateCcw size={17} />
          Reset filters
        </button>
      </div>

      {error && (
        <div className="mt-4 border border-red-200 bg-red-50 p-5 font-semibold text-red-700">
          {error}
        </div>
      )}

      {isLoading && (
        <div className="mt-4 flex min-h-64 items-center justify-center border border-neutral-200 bg-white">
          <div className="flex items-center gap-3 text-neutral-600">
            <LoaderCircle className="animate-spin" size={24} />
            Loading leaderboard...
          </div>
        </div>
      )}

      {!isLoading && !error && leaders.length === 0 && (
        <div className="mt-4 border border-dashed border-neutral-300 bg-white p-12 text-center text-neutral-500">
          No leaderboard records matched these filters.
        </div>
      )}

      {!isLoading && !error && leaders.length > 0 && (
        <div className="mt-4 overflow-hidden border border-neutral-200 bg-white shadow-sm">
          <LeaderboardHeader
            category={category}
            recordCount={leaders.length}
          />

          <div className="overflow-x-auto">
            {category === "fantasy" && (
              <FantasyTable leaders={leaders as FantasyLeader[]} />
            )}

            {category === "passing" && (
              <PassingTable leaders={leaders as PassingLeader[]} />
            )}

            {category === "rushing" && (
              <RushingTable leaders={leaders as RushingLeader[]} />
            )}

            {category === "receiving" && (
              <ReceivingTable leaders={leaders as ReceivingLeader[]} />
            )}

            {category === "weekly" && (
              <WeeklyTable leaders={leaders as WeeklyLeader[]} />
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function LeaderboardHeader({
  category,
  recordCount,
}: {
  category: LeaderCategory;
  recordCount: number;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
      <div>
        <h2 className="flex items-center gap-2 text-xl font-black text-neutral-950">
          <BarChart3 className="text-red-700" size={22} />
          {category[0].toUpperCase() + category.slice(1)} Leaders
        </h2>

        <p className="mt-1 text-sm font-semibold text-neutral-500">
          {ACTIVE_SEASON} regular season
        </p>
      </div>

      <span className="bg-neutral-100 px-3 py-1 text-xs font-black uppercase text-neutral-600">
        {recordCount} players
      </span>
    </div>
  );
}

function FantasyTable({
  leaders,
}: {
  leaders: FantasyLeader[];
}) {
  return (
    <table className="w-full min-w-[850px] text-left">
      <TableHeader
        headings={[
          "Rank",
          "Player",
          "Pos",
          "Team",
          "Games",
          "Total Points",
          "Points/Game",
        ]}
      />

      <tbody>
        {leaders.map((leader) => (
          <tr
            key={leader.player_id}
            className="border-b border-neutral-200 text-sm hover:bg-neutral-100"
          >
            <RankCell rank={leader.rank} />
            <PlayerCell leader={leader} />
            <DataCell value={leader.position ?? "-"} />
            <DataCell value={leader.team ?? "-"} />
            <DataCell value={leader.games_played} />
            <DataCell
              value={leader.total_fantasy_points.toFixed(1)}
              emphasized
            />
            <DataCell
              value={leader.fantasy_points_per_game.toFixed(1)}
            />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PassingTable({
  leaders,
}: {
  leaders: PassingLeader[];
}) {
  return (
    <table className="w-full min-w-[1000px] text-left">
      <TableHeader
        headings={[
          "Rank",
          "Player",
          "Team",
          "Attempts",
          "Completions",
          "Comp %",
          "Pass Yards",
          "Pass TD",
          "INT",
        ]}
      />

      <tbody>
        {leaders.map((leader) => (
          <tr
            key={leader.player_id}
            className="border-b border-neutral-200 text-sm hover:bg-neutral-100"
          >
            <RankCell rank={leader.rank} />
            <PlayerCell leader={leader} />
            <DataCell value={leader.team ?? "-"} />
            <DataCell value={leader.attempts} />
            <DataCell value={leader.completions} />
            <DataCell
              value={`${leader.completion_percentage.toFixed(1)}%`}
            />
            <DataCell
              value={leader.passing_yards.toLocaleString()}
              emphasized
            />
            <DataCell value={leader.passing_touchdowns} />
            <DataCell value={leader.interceptions} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RushingTable({
  leaders,
}: {
  leaders: RushingLeader[];
}) {
  return (
    <table className="w-full min-w-[900px] text-left">
      <TableHeader
        headings={[
          "Rank",
          "Player",
          "Pos",
          "Team",
          "Carries",
          "Rush Yards",
          "Rush TD",
          "Yards/Carry",
        ]}
      />

      <tbody>
        {leaders.map((leader) => (
          <tr
            key={leader.player_id}
            className="border-b border-neutral-200 text-sm hover:bg-neutral-100"
          >
            <RankCell rank={leader.rank} />
            <PlayerCell leader={leader} />
            <DataCell value={leader.position ?? "-"} />
            <DataCell value={leader.team ?? "-"} />
            <DataCell value={leader.carries} />
            <DataCell
              value={leader.rushing_yards.toLocaleString()}
              emphasized
            />
            <DataCell value={leader.rushing_touchdowns} />
            <DataCell value={leader.yards_per_carry.toFixed(1)} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ReceivingTable({
  leaders,
}: {
  leaders: ReceivingLeader[];
}) {
  return (
    <table className="w-full min-w-[1000px] text-left">
      <TableHeader
        headings={[
          "Rank",
          "Player",
          "Pos",
          "Team",
          "Targets",
          "Receptions",
          "Catch %",
          "Rec Yards",
          "Rec TD",
          "Yards/Rec",
        ]}
      />

      <tbody>
        {leaders.map((leader) => (
          <tr
            key={leader.player_id}
            className="border-b border-neutral-200 text-sm hover:bg-neutral-100"
          >
            <RankCell rank={leader.rank} />
            <PlayerCell leader={leader} />
            <DataCell value={leader.position ?? "-"} />
            <DataCell value={leader.team ?? "-"} />
            <DataCell value={leader.targets} />
            <DataCell value={leader.receptions} />
            <DataCell
              value={`${leader.catch_percentage.toFixed(1)}%`}
            />
            <DataCell
              value={leader.receiving_yards.toLocaleString()}
              emphasized
            />
            <DataCell value={leader.receiving_touchdowns} />
            <DataCell
              value={leader.yards_per_reception.toFixed(1)}
            />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function WeeklyTable({
  leaders,
}: {
  leaders: WeeklyLeader[];
}) {
  return (
    <table className="w-full min-w-[750px] text-left">
      <TableHeader
        headings={[
          "Rank",
          "Player",
          "Pos",
          "Team",
          "Week",
          "Fantasy Points",
        ]}
      />

      <tbody>
        {leaders.map((leader) => (
          <tr
            key={`${leader.player_id}-${leader.week}`}
            className="border-b border-neutral-200 text-sm hover:bg-neutral-100"
          >
            <RankCell rank={leader.rank} />
            <PlayerCell leader={leader} />
            <DataCell value={leader.position ?? "-"} />
            <DataCell value={leader.team ?? "-"} />
            <DataCell value={leader.week} />
            <DataCell
              value={leader.fantasy_points.toFixed(1)}
              emphasized
            />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TableHeader({
  headings,
}: {
  headings: string[];
}) {
  return (
    <thead>
      <tr className="bg-neutral-950 text-xs font-black uppercase tracking-wider text-white">
        {headings.map((heading) => (
          <th key={heading} className="px-5 py-4">
            {heading}
          </th>
        ))}
      </tr>
    </thead>
  );
}

function RankCell({
  rank,
}: {
  rank: number;
}) {
  return (
    <td className="px-5 py-4">
      <span
        className={[
          "inline-flex h-8 w-8 items-center justify-center rounded-full text-sm font-black",
          rank === 1
            ? "bg-red-700 text-white"
            : rank === 2
              ? "bg-neutral-300 text-neutral-900"
              : rank === 3
                ? "bg-neutral-200 text-neutral-900"
                : "bg-neutral-100 text-neutral-600",
        ].join(" ")}
      >
        {rank}
      </span>
    </td>
  );
}

function PlayerCell({
  leader,
}: {
  leader: {
    player_id: string;
    display_name: string;
  };
}) {
  return (
    <td className="px-5 py-4">
      <a
        href={`/players/${leader.player_id}`}
        className="font-black text-neutral-950 hover:text-red-700"
      >
        {leader.display_name}
      </a>
    </td>
  );
}

function DataCell({
  value,
  emphasized = false,
}: {
  value: string | number;
  emphasized?: boolean;
}) {
  return (
    <td
      className={[
        "px-5 py-4",
        emphasized
          ? "font-black text-red-700"
          : "font-semibold text-neutral-700",
      ].join(" ")}
    >
      {value}
    </td>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  disabled = false,
  children,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <div>
      <label className="mb-2 block text-sm font-black text-neutral-700">
        {label}
      </label>

      <div className="relative">
        <select
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
          className="w-full appearance-none rounded-sm border border-neutral-300 bg-white px-4 py-3 pr-10 font-semibold text-black outline-none transition focus:border-red-700 focus:ring-2 focus:ring-red-100 disabled:opacity-60"
        >
          {children}
        </select>

        <ChevronDown
          size={18}
          className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-neutral-500"
        />
      </div>
    </div>
  );
}
