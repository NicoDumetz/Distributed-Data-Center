// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : DataNodeCard.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { Activity, Cpu, HardDrive, MemoryStick, PowerOff, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { Meter } from "~/components/Meter";
import { HealthBadge } from "~/components/Status";
import { cn } from "~/helpers/Cn";
import { formatBytes, formatDuration, formatNumber, formatPercent, ratio } from "~/helpers/Format";
import type { DataNode } from "~/types/api";

function Metric({ icon, label, value }: { icon: ReactNode; label: string; value: ReactNode }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="text-slate-400">{icon}</span>
      <span className="text-slate-500">{label}</span>
      <span className="ml-auto font-medium tabular-nums text-slate-800">{value}</span>
    </div>
  );
}

interface DataNodeCardProps {
  node: DataNode;
  busy: boolean;
  isAdmin: boolean;
  onDecommission: () => void;
  onRecommission: () => void;
}

export function nodeId(node: DataNode): string {
  return node.name.split(":")[0];
}

export function DataNodeCard({ busy, isAdmin, node, onDecommission, onRecommission }: DataNodeCardProps) {
  const metrics = node.hadoop_metrics;
  const usedPercent = ratio(metrics?.used_bytes, metrics?.capacity_bytes);
  const memoryPercent = ratio(node.docker?.memory_usage_bytes, node.docker?.memory_limit_bytes);
  const inService = node.available && node.state === "In Service";
  const canRecommission = !node.available || node.state === "Decommissioned" || node.state === "Dead";

  return (
    <Card className={cn("flex flex-col", !node.available && "bg-slate-50/80")}>
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <div className={cn("flex h-9 w-9 items-center justify-center rounded-lg", node.available ? "bg-brand-50 text-brand-600" : "bg-slate-200 text-slate-500")}>
            <HardDrive className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">{nodeId(node)}</p>
            <p className="truncate font-mono text-[11px] text-slate-500">{node.address}</p>
          </div>
        </div>
        <HealthBadge status={node.available ? node.state : node.state === "Decommissioned" ? "Decommissioned" : "unavailable"} label={node.available ? node.state : node.state === "Dead" ? "Down" : node.state} />
      </div>
      <div className="flex-1 space-y-3 px-4 py-3">
        <Meter value={usedPercent} label="HDFS capacity used" detail={metrics?.capacity_bytes ? `${formatBytes(metrics.used_bytes)} / ${formatBytes(metrics.capacity_bytes)}` : "Unavailable"} />
        <div className="space-y-1.5">
          <Metric icon={<Activity className="h-3.5 w-3.5" />} label="Last heartbeat" value={node.available ? `${formatDuration(node.last_heartbeat_seconds)} ago` : "—"} />
          <Metric icon={<HardDrive className="h-3.5 w-3.5" />} label="Blocks" value={formatNumber(node.block_count)} />
          <Metric icon={<Cpu className="h-3.5 w-3.5" />} label="Container CPU" value={formatPercent(node.docker?.cpu_percent)} />
          <Metric
            icon={<MemoryStick className="h-3.5 w-3.5" />}
            label="Memory"
            value={node.docker?.memory_usage_bytes ? `${formatBytes(node.docker.memory_usage_bytes)}${memoryPercent !== null ? ` · ${formatPercent(memoryPercent, 0)}` : ""}` : "—"}
          />
          <Metric icon={<RotateCcw className="h-3.5 w-3.5" />} label="Container" value={node.docker ? `${node.docker.state ?? node.docker.status}${node.docker.restart_count ? ` · ${node.docker.restart_count} restarts` : ""}` : "Not observed"} />
        </div>
      </div>
      {isAdmin ? (
        <div className="flex gap-2 border-t border-slate-100 px-4 py-3">
          {inService ? (
            <Button size="sm" variant="secondary" className="flex-1" disabled={busy} icon={<PowerOff className="h-3.5 w-3.5 text-rose-600" />} onClick={onDecommission}>
              Decommission
            </Button>
          ) : null}
          {canRecommission ? (
            <Button size="sm" variant="secondary" className="flex-1" disabled={busy} icon={<RotateCcw className="h-3.5 w-3.5 text-emerald-600" />} onClick={onRecommission}>
              Recommission
            </Button>
          ) : null}
          {!inService && !canRecommission ? <p className="py-1.5 text-xs text-slate-500">Transition in progress…</p> : null}
        </div>
      ) : null}
    </Card>
  );
}
