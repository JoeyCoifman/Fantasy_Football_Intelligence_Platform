"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, LoaderCircle, Shield } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { previewLeagueInvitation } from "@/lib/fantasy-team-api";

export default function RegisterPage() {
  const router = useRouter();
  const { register } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState(getInitialEmail);
  const [inviteEmail, setInviteEmail] =
    useState(getInitialEmail);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] =
    useState("");
  const [isSubmitting, setIsSubmitting] =
    useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (inviteEmail) {
      return;
    }

    const token = getJoinTokenFromNext();

    if (!token) {
      return;
    }

    const controller = new AbortController();

    void previewLeagueInvitation(
      token,
      controller.signal,
    )
      .then((preview) => {
        setEmail(preview.invited_email);
        setInviteEmail(preview.invited_email);
      })
      .catch((requestError: unknown) => {
        if (
          requestError instanceof DOMException &&
          requestError.name === "AbortError"
        ) {
          return;
        }

        console.error(requestError);
      });

    return () => controller.abort();
  }, [inviteEmail]);

  async function submitRegister(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!displayName.trim()) {
      setError("Enter a display name.");
      return;
    }

    if (password.length < 10 || password.length > 128) {
      setError("Password must be between 10 and 128 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    setError("");

    try {
      await register(
        displayName.trim(),
        email.trim(),
        password,
      );
      redirectAfterAuth(router, getNextPath());
    } catch (requestError) {
      setError(getReadableError(requestError));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-6xl items-center">
      <div className="grid w-full gap-6 lg:grid-cols-[1fr_460px]">
        <div className="surface flex min-h-[30rem] flex-col justify-end overflow-hidden bg-neutral-900 p-8 text-white">
          <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-red-700">
            <Shield size={23} />
          </div>
          <p className="mt-8 text-xs font-black uppercase tracking-[0.2em] text-cyan-300">
            Fantasy IQ
          </p>
          <h1 className="mt-2 max-w-2xl text-5xl font-black tracking-tight">
            Create your Fantasy IQ account.
          </h1>
          <p className="mt-4 max-w-xl text-base font-semibold leading-7 text-neutral-300">
            Your account owns league memberships, teams, invitations, drafts,
            and future premium intelligence features.
          </p>
        </div>

        <form
          onSubmit={submitRegister}
          className="surface p-6"
        >
          <p className="text-xs font-black uppercase tracking-wider text-red-700">
            New Account
          </p>
          <h2 className="mt-1 text-3xl font-black text-neutral-950">
            Register
          </h2>

          {error && (
            <div className="mt-5 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 font-semibold text-red-700">
              <AlertCircle
                size={18}
                className="mt-0.5"
              />
              <p>{error}</p>
            </div>
          )}

          <label className="mt-6 block">
            <span className="text-sm font-black text-neutral-700">
              Display name
            </span>
            <input
              value={displayName}
              required
              maxLength={100}
              onChange={(event) =>
                setDisplayName(event.target.value)
              }
              className="field-control mt-2 px-4 py-3 font-semibold"
            />
          </label>

          <label className="mt-4 block">
            <span className="text-sm font-black text-neutral-700">
              Email
            </span>
            <input
              type="email"
              value={email}
              required
              readOnly={Boolean(inviteEmail)}
              onChange={(event) =>
                setEmail(event.target.value)
              }
              className="field-control mt-2 px-4 py-3 font-semibold read-only:bg-neutral-100 read-only:text-neutral-600"
            />
            {inviteEmail && (
              <span className="mt-2 block text-xs font-semibold leading-5 text-neutral-500">
                This invite was sent to {inviteEmail}.
              </span>
            )}
          </label>

          <label className="mt-4 block">
            <span className="text-sm font-black text-neutral-700">
              Password
            </span>
            <input
              type="password"
              value={password}
              required
              minLength={10}
              maxLength={128}
              autoComplete="new-password"
              aria-describedby="password-requirements"
              onChange={(event) =>
                setPassword(event.target.value)
              }
              className="field-control mt-2 px-4 py-3 font-semibold"
            />
            <span id="password-requirements" className="mt-2 block text-xs text-neutral-600">
              10 to 128 characters.
            </span>
          </label>

          <label className="mt-4 block">
            <span className="text-sm font-black text-neutral-700">
              Confirm password
            </span>
            <input
              type="password"
              value={confirmPassword}
              required
              minLength={10}
              maxLength={128}
              autoComplete="new-password"
              onChange={(event) =>
                setConfirmPassword(
                  event.target.value,
                )
              }
              className="field-control mt-2 px-4 py-3 font-semibold"
            />
          </label>

          <button
            type="submit"
            disabled={isSubmitting}
            className="mt-6 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-lg bg-red-700 px-5 py-3 text-sm font-black uppercase tracking-wide text-white transition hover:bg-red-800 disabled:bg-neutral-400"
          >
            {isSubmitting && (
              <LoaderCircle
                size={17}
                className="animate-spin"
              />
            )}
            Create Account
          </button>

          <p className="mt-5 text-sm font-semibold text-neutral-500">
            Already have an account?{" "}
            <Link
              href={buildLoginHref(email)}
              className="font-black text-red-700"
            >
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </section>
  );
}

function getReadableError(error: unknown) {
  if (
    error instanceof Error &&
    error.message
  ) {
    return error.message;
  }

  return "Registration failed.";
}

function getNextPath() {
  if (typeof window === "undefined") {
    return "/";
  }

  return (
    new URLSearchParams(window.location.search).get(
      "next",
    ) || "/"
  );
}

function redirectAfterAuth(
  router: ReturnType<typeof useRouter>,
  path: string,
) {
  router.replace(path);

  if (path !== "/" && typeof window !== "undefined") {
    window.location.assign(path);
  }
}

function buildLoginHref(currentEmail: string) {
  if (typeof window === "undefined") {
    return "/login";
  }

  const next = new URLSearchParams(
    window.location.search,
  ).get("next");
  const email =
    currentEmail ||
    new URLSearchParams(
    window.location.search,
  ).get("email") ||
    "";
  const params = new URLSearchParams();

  if (next) {
    params.set("next", next);
  }

  if (email) {
    params.set("email", email);
  }

  const query = params.toString();

  return query ? `/login?${query}` : "/login";
}

function getInitialEmail() {
  if (typeof window === "undefined") {
    return "";
  }

  return (
    new URLSearchParams(window.location.search).get(
      "email",
    ) ?? ""
  );
}

function getJoinTokenFromNext() {
  if (typeof window === "undefined") {
    return "";
  }

  const next = new URLSearchParams(
    window.location.search,
  ).get("next");

  if (!next) {
    return "";
  }

  try {
    const pathname = next.startsWith("http")
      ? new URL(next).pathname
      : next;
    const match = pathname.match(/^\/join\/([^/?#]+)/);

    return match?.[1] ?? "";
  } catch {
    return "";
  }
}
