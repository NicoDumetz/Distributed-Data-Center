// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BookOpen,
  Building2,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  Newspaper,
  Split,
  Trophy,
  UserCog,
  Users as UsersIcon,
  Workflow,
  X,
} from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { Health } from "~/api";
import { HealthBadge } from "~/components/Status";
import { APP_NAME, APP_SUBTITLE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { cn } from "~/helpers/Cn";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
  adminOnly?: boolean;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const iconClass = "h-4 w-4";

const navigation: NavSection[] = [
  {
    title: "Overview",
    items: [{ to: "/", label: "Dashboard", icon: <LayoutDashboard className={iconClass} /> }],
  },
  {
    title: "Course data",
    items: [
      { to: "/users", label: "Users", icon: <UsersIcon className={iconClass} /> },
      { to: "/articles", label: "Articles", icon: <Newspaper className={iconClass} /> },
      { to: "/reads", label: "Reads", icon: <BookOpen className={iconClass} /> },
      { to: "/popularity", label: "Popularity", icon: <Trophy className={iconClass} /> },
    ],
  },
  {
    title: "Distribution",
    items: [
      { to: "/distribution", label: "Data distribution", icon: <Split className={iconClass} /> },
      { to: "/architecture", label: "Live architecture", icon: <Workflow className={iconClass} /> },
      { to: "/monitoring", label: "Monitoring", icon: <Activity className={iconClass} />, adminOnly: true },
      { to: "/cluster", label: "Cluster & HDFS", icon: <Network className={iconClass} />, adminOnly: true },
      { to: "/migration", label: "Data center migration", icon: <Building2 className={iconClass} />, adminOnly: true },
    ],
  },
  {
    title: "Administration",
    items: [{ to: "/accounts", label: "Accounts", icon: <UserCog className={iconClass} />, adminOnly: true }],
  },
];

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { isAdmin, logout, user } = useAuth();
  const readiness = useQuery({ queryKey: queryKeys.readiness, queryFn: Health.readiness, refetchInterval: 15000 });

  return (
    <div className="flex h-full flex-col bg-slate-900 text-slate-300">
      <div className="border-b border-white/10 px-5 py-4 leading-tight">
        <p className="text-[15px] font-semibold text-white">{APP_NAME}</p>
        <p className="mt-0.5 text-xs text-slate-500">{APP_SUBTITLE}</p>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-2">
        {navigation.map((section) => {
          const items = section.items.filter((item) => !item.adminOnly || isAdmin);
          if (items.length === 0) {
            return null;
          }
          return (
            <div key={section.title}>
              <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{section.title}</p>
              <ul className="space-y-0.5">
                {items.map((item) => (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.to === "/"}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition",
                          isActive ? "bg-white/10 text-white" : "text-slate-400 hover:bg-white/5 hover:text-slate-100",
                        )
                      }
                    >
                      {item.icon}
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </nav>

      <div className="space-y-3 border-t border-white/10 p-4">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">Platform</span>
          {readiness.data ? <HealthBadge status={readiness.data.status} label={readiness.data.status === "ok" ? "Operational" : "Degraded"} /> : <HealthBadge status="unknown" label="Unreachable" />}
        </div>
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/10 text-xs font-semibold uppercase text-white">{user?.username.slice(0, 2)}</div>
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate text-sm font-medium text-white">{user?.username}</p>
            <p className="text-xs text-slate-400">{user?.role === "ADMIN" ? "Administrator" : "Editor"}</p>
          </div>
          <button type="button" onClick={logout} title="Sign out" className="rounded-md p-1.5 text-slate-400 transition hover:bg-white/10 hover:text-white">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="fixed inset-y-0 w-64">
          <Sidebar />
        </div>
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-64 animate-slide-up">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </div>
          <button type="button" onClick={() => setMobileOpen(false)} className="absolute left-[17rem] top-4 rounded-md bg-white/10 p-1.5 text-white">
            <X className="h-5 w-5" />
          </button>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur lg:hidden">
          <button type="button" onClick={() => setMobileOpen(true)} className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100">
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-semibold text-slate-900">{APP_NAME}</span>
        </header>
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
