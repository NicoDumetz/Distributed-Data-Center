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

import type { BadgeTone } from "~/components/Badge";
import { Badge } from "~/components/Badge";
import { humanize } from "~/helpers/Format";
import type { ClusterOperationStatus } from "~/types/api";

export function healthTone(status: string | null | undefined): BadgeTone {
  switch (status) {
    case "ok":
    case "running":
    case "healthy":
    case "In Service":
      return "green";
    case "partial":
    case "degraded":
    case "starting":
    case "restarting":
    case "Decommission In Progress":
      return "amber";
    case "Decommissioned":
    case "exited":
    case "stopped":
    case "created":
      return "slate";
    default:
      return "red";
  }
}

export function HealthBadge({ status, label }: { status: string | null | undefined; label?: string }) {
  const tone = healthTone(status);
  return (
    <Badge tone={tone} dot>
      {label ?? (status === "ok" ? "Healthy" : humanize(status ?? "unknown"))}
    </Badge>
  );
}

const operationTones: Record<ClusterOperationStatus, BadgeTone> = {
  queued: "slate",
  running: "blue",
  completed: "green",
  refused: "amber",
  unavailable: "amber",
  failed: "red",
};

export function OperationStatusBadge({ status }: { status: ClusterOperationStatus }) {
  return (
    <Badge tone={operationTones[status]} dot>
      {humanize(status)}
    </Badge>
  );
}

export function RoleBadge({ role }: { role: string }) {
  return <Badge tone={role === "ADMIN" ? "blue" : "slate"}>{role === "ADMIN" ? "Administrator" : "Editor"}</Badge>;
}
