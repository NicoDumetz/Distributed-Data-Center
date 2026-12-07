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
// Created     : Monday December 07 2026
//
// ===========================================================================

import { Database } from "lucide-react";

import { cn } from "~/helpers/Cn";
import { FRAGMENT_LABELS } from "~/helpers/Placement";
import type { Fragment } from "~/types/api";

const fragmentClasses: Record<Fragment, string> = {
  dbms1: "bg-dbms1-50 text-dbms1-700 ring-dbms1-200",
  dbms2: "bg-dbms2-50 text-dbms2-700 ring-dbms2-200",
};

interface DbmsBadgeProps {
  fragment: Fragment | null;
  className?: string;
  title?: string;
}

export function DbmsBadge({ className, fragment, title }: DbmsBadgeProps) {
  if (!fragment) {
    return <span className="text-slate-400">—</span>;
  }
  return (
    <span title={title ?? `Stored on ${FRAGMENT_LABELS[fragment]}`} className={cn("inline-flex items-center gap-1 whitespace-nowrap rounded-md px-1.5 py-0.5 text-xs font-semibold ring-1 ring-inset", fragmentClasses[fragment], className)}>
      <Database className="h-3 w-3" />
      {FRAGMENT_LABELS[fragment]}
    </span>
  );
}

export function PlacementBadges({ fragments, className }: { fragments: Fragment[]; className?: string }) {
  if (fragments.length === 0) {
    return <span className="text-slate-400">—</span>;
  }
  return (
    <span className={cn("inline-flex flex-wrap items-center gap-1", className)} title={fragments.length > 1 ? "Replicated on both DBMS" : undefined}>
      {fragments.map((fragment) => (
        <DbmsBadge key={fragment} fragment={fragment} />
      ))}
    </span>
  );
}
