"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  ArrowLeftRight,
  BarChart3,
  Gamepad2,
  Home,
  Menu,
  Search,
  Settings,
  Shield,
  Users,
  X,
} from "lucide-react";

const navigationItems = [
  { label: "Home", href: "/", icon: Home },
  { label: "Players", href: "/players", icon: Search },
  { label: "Compare", href: "/compare", icon: ArrowLeftRight },
  { label: "Games", href: "/games", icon: Gamepad2 },
  { label: "Leaders", href: "/leaders", icon: BarChart3 },
  { label: "My Team", href: "/my-team", icon: Users },
  { label: "Trades", href: "/trade-analyzer", icon: Shield },
  { label: "Settings", href: "/settings", icon: Settings },
];

export default function Sidebar() {
  const pathname = usePathname();
  const [isOpen, setIsOpen] = useState(false);

  function closeMenu() {
    setIsOpen(false);
  }

  return (
    <header className="sticky top-0 z-50 border-b border-neutral-300 bg-neutral-950 text-white shadow-sm">
      <div className="mx-auto flex h-14 max-w-7xl items-center px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          onClick={closeMenu}
          className="flex h-14 items-center bg-red-700 px-4 text-white"
        >
          <Shield size={20} />
          <span className="ml-2 text-lg font-black tracking-tight">
            Fantasy IQ
          </span>
        </Link>

        <nav className="ml-5 hidden h-full items-center gap-1 lg:flex">
          {navigationItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                className={[
                  "flex h-full items-center gap-1.5 border-b-2 px-3 text-sm font-bold transition",
                  isActive
                    ? "border-red-600 bg-white/10 text-white"
                    : "border-transparent text-neutral-200 hover:bg-white/10 hover:text-white",
                ].join(" ")}
              >
                <Icon size={16} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto hidden items-center gap-2 text-xs font-bold uppercase tracking-wide text-neutral-300 xl:flex">
          <span className="rounded bg-white px-2 py-1 text-red-700">NFL</span>
          <span>Fantasy</span>
        </div>

        <button
          type="button"
          aria-label="Open navigation menu"
          onClick={() => setIsOpen(true)}
          className="ml-auto rounded-md p-2 text-white transition hover:bg-white/10 lg:hidden"
        >
          <Menu size={23} />
        </button>
      </div>

      {isOpen && (
        <div className="border-t border-white/10 bg-neutral-950 lg:hidden">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
            <span className="text-sm font-bold">Navigation</span>
            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={closeMenu}
              className="rounded-md p-2 text-neutral-300 hover:bg-white/10 hover:text-white"
            >
              <X size={20} />
            </button>
          </div>

          <nav className="mx-auto grid max-w-7xl gap-1 px-4 pb-4">
            {navigationItems.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={closeMenu}
                  className={[
                    "flex items-center gap-3 rounded-md px-3 py-3 text-sm font-bold transition",
                    isActive
                      ? "bg-red-700 text-white"
                      : "text-neutral-200 hover:bg-white/10 hover:text-white",
                  ].join(" ")}
                >
                  <Icon size={18} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
}
