"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import Sidebar from "@/components/sidebar";
import { useAuth } from "@/components/auth/auth-provider";

const PUBLIC_PATHS = [
  "/",
  "/login",
  "/register",
];

const PROTECTED_PREFIXES = [
  "/dashboard",
  "/leagues",
  "/my-team",
];

export function AppShell({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, isLoading } = useAuth();
  const isPublicPath = PUBLIC_PATHS.includes(pathname);
  const isProtectedPath = PROTECTED_PREFIXES.some(
    (prefix) => pathname.startsWith(prefix),
  );

  useEffect(() => {
    if (isLoading) {
      return;
    }

    if (!session && isProtectedPath) {
      const next = encodeURIComponent(pathname);
      router.replace(`/login?next=${next}`);
      return;
    }

    if (
      session &&
      (pathname === "/login" ||
        pathname === "/register")
    ) {
      router.replace(getPostAuthRedirectPath());
    }
  }, [
    isLoading,
    isProtectedPath,
    pathname,
    router,
    session,
  ]);

  const showSidebar = Boolean(session) && !isPublicPath;

  if (isLoading && isProtectedPath) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl items-center justify-center px-4">
        <div className="surface p-6 text-center font-semibold text-neutral-600">
          Loading Fantasy IQ...
        </div>
      </main>
    );
  }

  if (!isLoading && !session && isProtectedPath) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl items-center justify-center px-4">
        <div className="surface p-6 text-center font-semibold text-neutral-600">
          Redirecting to sign in...
        </div>
      </main>
    );
  }

  return (
    <>
      {showSidebar && <Sidebar />}
      <main className="mx-auto min-h-screen max-w-[104rem] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {children}
      </main>
    </>
  );
}

function getPostAuthRedirectPath() {
  if (typeof window === "undefined") {
    return "/";
  }

  const next = new URLSearchParams(
    window.location.search,
  ).get("next");

  if (!next) {
    return "/";
  }

  if (!next.startsWith("/") || next.startsWith("//")) {
    return "/";
  }

  return next;
}
