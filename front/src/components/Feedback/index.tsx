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

import { AlertCircle, Inbox, Loader2, RotateCw } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "~/components/Button";
import { cn } from "~/helpers/Cn";
import { errorMessage } from "~/helpers/Errors";

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-5 w-5 animate-spin text-brand-600", className)} />;
}

export function LoadingState({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-3 py-12 text-sm text-slate-500", className)}>
      <Spinner />
      {label}
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description?: ReactNode;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({ action, className, description, icon, title }: EmptyStateProps) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 py-8 text-center", className)}>
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-400">{icon ?? <Inbox className="h-5 w-5" />}</div>
      <p className="mt-1 text-sm font-medium text-slate-900">{title}</p>
      {description ? <p className="max-w-sm text-sm text-slate-500">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 py-10 text-center", className)}>
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-rose-50 text-rose-500">
        <AlertCircle className="h-5 w-5" />
      </div>
      <p className="mt-1 text-sm font-medium text-slate-900">Unable to load data</p>
      <p className="max-w-md text-sm text-slate-500">{errorMessage(error)}</p>
      {onRetry ? (
        <Button variant="secondary" size="sm" className="mt-2" icon={<RotateCw className="h-3.5 w-3.5" />} onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  );
}

export function Callout({ children, tone = "info", className }: { children: ReactNode; tone?: "info" | "warning" | "danger"; className?: string }) {
  const toneClasses = {
    info: "border-brand-200 bg-brand-50 text-brand-900",
    warning: "border-amber-200 bg-amber-50 text-amber-900",
    danger: "border-rose-200 bg-rose-50 text-rose-900",
  };
  return <div className={cn("rounded-lg border px-4 py-3 text-sm", toneClasses[tone], className)}>{children}</div>;
}
