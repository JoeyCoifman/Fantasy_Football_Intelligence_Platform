"use client";

import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { LeaguePageShell } from "@/components/league/league-navigation";
import {
  ErrorState,
  LoadingState,
} from "@/components/platform-ui";
import { getFantasyLeague } from "@/lib/fantasy-team-api";
import {
  getReadableErrorMessage,
  isAbortError,
} from "@/lib/league-format";
import type { FantasyLeague } from "@/types/fantasy-team";

export function LeagueDataPage({
  children,
}: {
  children: (league: FantasyLeague) => React.ReactNode;
}) {
  const params = useParams<{
    leagueId: string;
  }>();
  const leagueId = useMemo(
    () => Number(params.leagueId),
    [params.leagueId],
  );
  const hasInvalidLeagueId =
    !Number.isInteger(leagueId) || leagueId <= 0;
  const [league, setLeague] =
    useState<FantasyLeague | null>(null);
  const [isLoading, setIsLoading] =
    useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (hasInvalidLeagueId) {
      return;
    }

    const controller = new AbortController();

    const timer = window.setTimeout(() => {
      setIsLoading(true);
      setError("");

      void getFantasyLeague(
        leagueId,
        controller.signal,
      )
        .then(setLeague)
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) {
            return;
          }

          console.error(requestError);
          setError(
            getReadableErrorMessage(
              requestError,
              "League could not be loaded.",
            ),
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setIsLoading(false);
          }
        });
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [hasInvalidLeagueId, leagueId]);

  if (hasInvalidLeagueId) {
    return <ErrorState message="Invalid league ID." />;
  }

  if (isLoading) {
    return <LoadingState label="Loading league..." />;
  }

  if (error) {
    return <ErrorState message={error} />;
  }

  if (!league) {
    return <ErrorState message="League not found." />;
  }

  return (
    <LeaguePageShell league={league}>
      {children(league)}
    </LeaguePageShell>
  );
}
