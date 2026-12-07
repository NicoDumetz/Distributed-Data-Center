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

import type { ReactNode } from "react";

import { cn } from "~/helpers/Cn";

export type BadgeTone = "slate" | "green" | "red" | "amber" | "blue" | "violet" | "teal";

const toneClasses: Record<BadgeTone, string> = {
  slate: "bg-slate-100 text-slate-700 ring-slate-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  red: "bg-rose-50 text-rose-700 ring-rose-200",
  amber: "bg-amber-50 text-amber-800 ring-amber-200",
  blue: "bg-brand-50 text-brand-700 ring-brand-200",
  violet: "bg-dbms1-50 text-dbms1-700 ring-dbms1-200",
  teal: "bg-dbms2-50 text-dbms2-700 ring-dbms2-200",
};

const dotClasses: Record<BadgeTone, string> = {
  slate: "bg-slate-400",
  green: "bg-emerald-500",
  red: "bg-rose-500",
  amber: "bg-amber-500",
  blue: "bg-brand-500",
  violet: "bg-dbms1-500",
  teal: "bg-dbms2-500",
};

interface BadgeProps {
  tone?: BadgeTone;
  dot?: boolean;
  pulse?: boolean;
  icon?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function Badge({ children, className, dot = false, icon, pulse = false, tone = "slate" }: BadgeProps) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", toneClasses[tone], className)}>
      {dot ? (
        <span className="relative flex h-1.5 w-1.5">
          {pulse ? <span className={cn("absolute inline-flex h-full w-full animate-ping rounded-full opacity-60", dotClasses[tone])} /> : null}
          <span className={cn("relative inline-flex h-1.5 w-1.5 rounded-full", dotClasses[tone])} />
        </span>
      ) : null}
      {icon}
      {children}
    </span>
  );
}
