"use client";

import { DraftAssistantExperience } from "@/app/draft-assistant/page";
import { LeagueDataPage } from "@/components/league/league-data-page";

export default function LeagueDraftPage() {
  return (
    <LeagueDataPage>
      {(league) => (
        <DraftAssistantExperience
          embeddedLeague={league}
          redirectToDraftRoom
          hideHeader
          hasPremiumAccess
        />
      )}
    </LeagueDataPage>
  );
}
