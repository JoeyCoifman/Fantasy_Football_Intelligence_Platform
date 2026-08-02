import { Bell, Database, SlidersHorizontal } from "lucide-react";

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
      <p className="text-xs font-black uppercase tracking-wider text-red-700">
        Preferences
      </p>

      <h1 className="mt-2 text-3xl font-black text-neutral-950">Settings</h1>

      <p className="mt-2 max-w-2xl text-neutral-600">
        Manage platform preferences and fantasy scoring options.
      </p>

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {settingsGroups.map((group) => {
          const Icon = group.icon;

          return (
            <div
              key={group.label}
              className="border border-neutral-200 bg-white p-5 shadow-sm"
            >
              <div className="rounded-sm bg-neutral-950 p-3 text-white">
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

      <div className="mt-4 bg-neutral-950 p-5 text-white shadow-sm">
        <h2 className="text-lg font-black text-white">Configuration Status</h2>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-neutral-300">
          Settings controls will be added here without changing the visual flow
          of the page.
        </p>
      </div>
    </section>
  );
}
