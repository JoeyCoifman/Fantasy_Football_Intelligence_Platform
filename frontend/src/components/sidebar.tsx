"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  ArrowLeftRight,
  BarChart3,
  ClipboardList,
  ClipboardPenLine,
  Gamepad2,
  Home,
  Trophy,
  Menu,
  Search,
  Settings,
  Shield,
  Users,
  X,
} from "lucide-react";

import { AccountMenu } from "@/components/account-menu";
import DataStatusBadge from "@/components/data-status-badge";

const navigationItems = [
  { label: "Dashboard", href: "/dashboard", icon: Home },
  { label: "My Leagues", href: "/leagues", icon: Trophy },
  { label: "Players", href: "/players", icon: Search },
  { label: "Projections", href: "/projections", icon: BarChart3 },
  { label: "Compare", href: "/compare", icon: ArrowLeftRight },
  { label: "Games", href: "/games", icon: Gamepad2 },
  { label: "Leaders", href: "/leaders", icon: BarChart3 },
  { label: "My Team", href: "/my-team", icon: Users },
  { label: "Draft", href: "/draft-assistant", icon: ClipboardList },
  { label: "Draft Simulator", href: "/draft-simulator", icon: ClipboardPenLine },
  { label: "Trades", href: "/trade-analyzer", icon: Shield },
  { label: "Operations", href: "/system-status", icon: Shield },
  { label: "Settings", href: "/settings", icon: Settings },
];

export default function Sidebar() {
  const pathname = usePathname();
  const [isOpen, setIsOpen] = useState(false);

  function closeMenu() {
    setIsOpen(false);
  }

  return (
    <header className="sticky top-0 z-50 border-b border-slate-800 bg-[#070b1a] text-white shadow-lg shadow-slate-950/20">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          onClick={closeMenu}
          className="flex w-[168px] shrink-0 items-center gap-3 rounded-lg px-1 py-2 text-white transition hover:bg-white/5 xl:w-[188px]"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-700 text-white shadow-sm shadow-red-950/40 ring-1 ring-white/10">
            <Shield size={19} />
          </span>
          <span className="leading-tight">
            <span className="block whitespace-nowrap text-lg font-black tracking-tight">
              Fantasy IQ
            </span>
            <span className="hidden whitespace-nowrap text-[10px] font-black uppercase tracking-[0.18em] text-cyan-300 xl:block">
              NFL Intelligence
            </span>
          </span>
        </Link>

        <div className="hidden h-8 w-px shrink-0 bg-white/10 lg:block" />

        <nav className="nav-scrollbar hidden min-w-0 flex-1 flex-nowrap items-center justify-start gap-0.5 overflow-x-auto pb-1 lg:flex xl:gap-1">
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
                  "flex shrink-0 items-center gap-1 rounded-lg border px-2 py-2 text-xs font-bold transition xl:gap-1.5 xl:px-2.5 2xl:px-3 2xl:text-sm",
                  isActive
                    ? "border-white/10 bg-white/10 text-white shadow-sm"
                    : "border-transparent text-slate-300 hover:border-white/10 hover:bg-white/5 hover:text-white",
                ].join(" ")}
              >
                <Icon size={16} className="shrink-0" />
                <span className="whitespace-nowrap">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto hidden min-w-fit shrink-0 items-stretch min-[1700px]:flex">
          <DataStatusBadge />
        </div>

        <div className="hidden min-w-0 shrink-0 xl:block">
          <AccountMenu />
        </div>

        <button
          type="button"
          aria-label="Open navigation menu"
          onClick={() => setIsOpen(true)}
          className="ml-auto rounded-lg p-2 text-slate-200 transition hover:bg-white/10 hover:text-white lg:hidden"
        >
          <Menu size={23} />
        </button>
      </div>

      {isOpen && (
        <div className="border-t border-white/10 bg-[#070b1a] lg:hidden">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
            <span className="text-sm font-bold text-white">Navigation</span>

            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={closeMenu}
              className="rounded-lg p-2 text-slate-300 hover:bg-white/10 hover:text-white"
            >
              <X size={20} />
            </button>
          </div>

          <div className="border-t border-white/10 p-3">
            <DataStatusBadge />
          </div>

          <div className="border-t border-white/10 px-4 py-3">
            <AccountMenu onCloseNavigation={closeMenu} />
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
                    "flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-bold transition",
                    isActive
                      ? "bg-white/10 text-white"
                      : "text-slate-300 hover:bg-white/5 hover:text-white",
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
