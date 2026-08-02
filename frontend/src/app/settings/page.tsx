import { Bell, Database, SlidersHorizontal } from "lucide-react";
import { PageHeader } from "@/components/platform-ui";

const settingsGroups = [
  {
    label: "Scoring",
    description: "Fantasy scoring profiles and roster defaults.",
    icon: SlidersHorizontal,
  },
  {
    label: "Data",
    description: "API connection status and refresh preferences.",
    icon: Database,
  },
  {
    label: "Alerts",
    description: "Player, roster, and matchup notification rules.",
    icon: Bell,
  },
];

export default function SettingsPage() {
  return (
    <section className="mx-auto max-w-6xl">
      <PageHeader
        eyebrow="Preferences"
        title="Settings"
        description="Manage platform preferences and fantasy scoring options."
      />

      <div className="mt-6 grid gap-5 md:grid-cols-3">
        {settingsGroups.map((group) => {
          const Icon = group.icon;

          return (
            <div
              key={group.label}
              className="surface p-5"
            >
              <div className="inline-flex rounded-lg bg-neutral-900 p-3 text-white">
                <Icon size={22} />
              </div>
              <h2 className="mt-4 text-xl font-black text-neutral-950">
                {group.label}
              </h2>
              <p className="mt-2 text-sm leading-6 text-neutral-600">
                {group.description}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-5 rounded-lg bg-neutral-900 p-5 text-white shadow-sm">
        <h2 className="text-lg font-black text-white">Configuration Status</h2>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-neutral-300">
          Settings controls will be added here without changing the visual flow
          of the page.
        </p>
      </div>
    </section>
  );
}
