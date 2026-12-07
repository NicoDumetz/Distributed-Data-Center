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

import { cn } from "~/helpers/Cn";
import { formatPercent } from "~/helpers/Format";

interface MeterProps {
  value: number | null;
  label?: string;
  detail?: string;
  className?: string;
  progress?: boolean;
}

function meterColor(value: number): string {
  if (value >= 90) {
    return "bg-rose-500";
  }
  if (value >= 75) {
    return "bg-amber-500";
  }
  return "bg-brand-500";
}

export function Meter({ className, detail, label, progress = false, value }: MeterProps) {
  const clamped = value === null ? 0 : Math.min(Math.max(value, 0), 100);
  return (
    <div className={cn("w-full", className)}>
      {label || detail ? (
        <div className="mb-1 flex items-baseline justify-between gap-2 text-xs">
          <span className="text-slate-500">{label}</span>
          <span className="tabular-nums text-slate-700">{detail ?? formatPercent(value)}</span>
        </div>
      ) : null}
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className={cn("h-full rounded-full transition-all duration-500", value === null ? "bg-slate-200" : progress ? "bg-brand-500" : meterColor(clamped))} style={{ width: `${value === null ? 0 : Math.max(clamped, 1)}%` }} />
      </div>
    </div>
  );
}
