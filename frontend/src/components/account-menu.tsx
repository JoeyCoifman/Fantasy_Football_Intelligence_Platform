"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import {
  Camera,
  LoaderCircle,
  LogOut,
  Save,
  User,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { listNflTeams } from "@/lib/teams";

export function AccountMenu({
  onCloseNavigation,
}: {
  onCloseNavigation?: () => void;
}) {
  const router = useRouter();
  const { user, logout, updateProfile } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const [displayName, setDisplayName] = useState("");
  const [avatarUrl, setAvatarUrl] = useState("");
  const [favoriteNflTeam, setFavoriteNflTeam] =
    useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");

  function openProfile() {
    if (!user) {
      return;
    }

    setDisplayName(user.display_name);
    setAvatarUrl(user.avatar_url ?? "");
    setFavoriteNflTeam(user.favorite_nfl_team ?? "");
    setError("");
    setIsOpen(true);
  }

  async function submitProfile(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!displayName.trim()) {
      setError("Display name is required.");
      return;
    }

    setIsSaving(true);
    setError("");

    try {
      await updateProfile({
        displayName: displayName.trim(),
        avatarUrl: avatarUrl.trim() || null,
        favoriteNflTeam:
          favoriteNflTeam.trim() || null,
      });
      setIsOpen(false);
    } catch (requestError) {
      setError(getReadableError(requestError));
    } finally {
      setIsSaving(false);
    }
  }

  function handleLogout() {
    logout();
    setIsOpen(false);
    onCloseNavigation?.();
    router.replace("/login");
  }

  if (!user) {
    return null;
  }

  return (
    <>
      <button
        type="button"
        onClick={openProfile}
        className="flex min-w-0 items-center gap-3 rounded-lg px-2 py-2 text-left transition hover:bg-white/10"
      >
        <ProfileAvatar
          avatarUrl={user.avatar_url}
          displayName={user.display_name}
        />
        <span className="min-w-0">
          <span className="block truncate text-xs font-black text-white">
            {user.display_name}
          </span>
          <span className="block truncate text-[0.68rem] font-semibold text-slate-400">
            {user.email}
          </span>
        </span>
      </button>

      {isOpen && (
        <div className="fixed inset-0 z-[80] flex items-center justify-center bg-slate-950/55 px-4 py-6">
          <div className="surface w-full max-w-xl overflow-hidden">
            <div className="flex items-center justify-between gap-4 border-b border-neutral-100 px-5 py-4">
              <div>
                <p className="text-xs font-black uppercase tracking-wider text-red-700">
                  Account
                </p>
                <h2 className="mt-1 text-2xl font-black text-neutral-950">
                  Profile
                </h2>
              </div>
              <button
                type="button"
                aria-label="Close profile"
                onClick={() => setIsOpen(false)}
                className="flex h-10 w-10 items-center justify-center rounded-lg border border-neutral-200 text-neutral-700 transition hover:bg-neutral-100"
              >
                <X size={18} />
              </button>
            </div>

            <form
              onSubmit={submitProfile}
              className="space-y-5 p-5"
            >
              <div className="flex items-center gap-4">
                <ProfileAvatar
                  avatarUrl={avatarUrl || null}
                  displayName={displayName || user.display_name}
                  size="large"
                />
                <div className="min-w-0">
                  <p className="font-black text-neutral-950">
                    {user.email}
                  </p>
                  <p className="mt-1 text-sm font-semibold text-neutral-500">
                    This is the name and photo other league managers see.
                  </p>
                </div>
              </div>

              {error && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">
                  {error}
                </div>
              )}

              <label className="block">
                <span className="text-sm font-black text-neutral-700">
                  Display name
                </span>
                <input
                  value={displayName}
                  onChange={(event) =>
                    setDisplayName(event.target.value)
                  }
                  className="field-control mt-2 px-4 py-3 font-semibold"
                />
              </label>

              <label className="block">
                <span className="flex items-center gap-2 text-sm font-black text-neutral-700">
                  <Camera size={16} />
                  Profile photo URL
                </span>
                <input
                  value={avatarUrl}
                  onChange={(event) =>
                    setAvatarUrl(event.target.value)
                  }
                  placeholder="https://..."
                  className="field-control mt-2 px-4 py-3 font-semibold"
                />
              </label>

              <label className="block">
                <span className="text-sm font-black text-neutral-700">
                  Favorite NFL team
                </span>
                <select
                  value={favoriteNflTeam}
                  onChange={(event) =>
                    setFavoriteNflTeam(
                      event.target.value,
                    )
                  }
                  className="field-control mt-2 px-4 py-3 font-semibold"
                >
                  <option value="">No team selected</option>
                  {listNflTeams().map((team) => (
                    <option
                      key={team.abbreviation}
                      value={team.abbreviation}
                    >
                      {team.fullName}
                    </option>
                  ))}
                </select>
              </label>

              <div className="flex flex-col gap-3 border-t border-neutral-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-neutral-300 bg-white px-5 py-3 text-sm font-black uppercase tracking-wide text-neutral-800 transition hover:bg-neutral-100"
                >
                  <LogOut size={17} />
                  Logout
                </button>
                <button
                  type="submit"
                  disabled={isSaving}
                  className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400"
                >
                  {isSaving ? (
                    <LoaderCircle
                      size={17}
                      className="animate-spin"
                    />
                  ) : (
                    <Save size={17} />
                  )}
                  Save Profile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

function ProfileAvatar({
  avatarUrl,
  displayName,
  size = "default",
}: {
  avatarUrl: string | null;
  displayName: string;
  size?: "default" | "large";
}) {
  const className =
    size === "large"
      ? "h-16 w-16 text-lg"
      : "h-10 w-10 text-sm";

  if (avatarUrl) {
    return (
      <span
        className={[
          "shrink-0 overflow-hidden rounded-lg bg-neutral-900 bg-cover bg-center ring-1 ring-white/10",
          className,
        ].join(" ")}
        style={{
          backgroundImage: `url("${avatarUrl.replaceAll('"', "%22")}")`,
        }}
        aria-hidden="true"
      />
    );
  }

  return (
    <span
      className={[
        "flex shrink-0 items-center justify-center rounded-lg bg-red-700 font-black text-white ring-1 ring-white/10",
        className,
      ].join(" ")}
    >
      {getInitials(displayName) || <User size={18} />}
    </span>
  );
}

function getInitials(name: string) {
  return name
    .split(" ")
    .map((part) => part.trim()[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function getReadableError(error: unknown) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return "Profile could not be updated.";
}
