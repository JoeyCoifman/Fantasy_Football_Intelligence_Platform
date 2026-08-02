import { ShieldCheck, Users } from "lucide-react";
import { PageHeader } from "@/components/platform-ui";

const rosterSlots = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "DST"];

export default function MyTeamPage() {
  return (
    <section className="mx-auto max-w-6xl">
      <PageHeader
        eyebrow="Roster"
        title="My Team"
        description="Manage your fantasy roster and review team performance."
      />

      <div className="mt-6 grid gap-5 lg:grid-cols-[0.8fr_1.2fr]">
        <div className="rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-red-700 p-2 text-white">
              <Users size={20} />
            </div>
            <h2 className="text-lg font-black text-white">Team Snapshot</h2>
          </div>

          <p className="mt-4 text-sm leading-6 text-neutral-300">
            League import, scoring settings, and roster health will appear here
            once team sync is connected.
          </p>
        </div>

        <div className="surface p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-neutral-900 p-2 text-white">
              <ShieldCheck size={20} />
            </div>
            <h2 className="text-lg font-black text-neutral-950">Lineup Slots</h2>
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {rosterSlots.map((slot, index) => (
              <div
                key={`${slot}-${index}`}
                className="rounded-lg border border-neutral-200 bg-neutral-50 p-4"
              >
                <p className="text-xs font-black text-red-700">{slot}</p>
                <p className="mt-2 text-sm font-black text-neutral-950">
                  Unassigned
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
