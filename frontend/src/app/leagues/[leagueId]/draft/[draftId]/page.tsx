"use client";

import { useParams } from "next/navigation";
import { useMemo } from "react";
import { useState } from "react";
import { Copy } from "lucide-react";

import { DraftAssistantExperience } from "@/app/draft-assistant/page";
import { LeagueDataPage } from "@/components/league/league-data-page";
import { ErrorState } from "@/components/platform-ui";

export default function LeagueDraftRoomPage() {
  const params = useParams<{
    draftId: string;
  }>();
  const draftSessionId = useMemo(
    () => Number(params.draftId),
    [params.draftId],
  );
  const hasInvalidDraftId =
    !Number.isInteger(draftSessionId) ||
    draftSessionId <= 0;
  const [copied, setCopied] = useState(false);

  async function copyDraftLink() {
    await navigator.clipboard.writeText(window.location.href);
    setCopied(true);
  }

  if (hasInvalidDraftId) {
    return <ErrorState message="Invalid draft ID." />;
  }

  return (
    <LeagueDataPage>
      {(league) => (
        <div>
          <div className="flex justify-end">
            <button type="button" onClick={() => void copyDraftLink()} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-neutral-300 bg-white px-4 py-2 text-sm font-black text-neutral-800 hover:bg-neutral-50">
              <Copy size={16} /> {copied ? "Draft Link Copied" : "Copy Draft Link"}
            </button>
          </div>
          <DraftAssistantExperience
            embeddedLeague={league}
            initialDraftSessionId={draftSessionId}
            hideHeader
            hasPremiumAccess
          />
        </div>
      )}
    </LeagueDataPage>
  );
}
