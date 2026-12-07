// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : Topology.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { Database, HardDrive, Monitor, Server, Workflow } from "lucide-react";
import type { ReactNode } from "react";

import { healthTone } from "~/components/Status";
import { cn } from "~/helpers/Cn";
import type { DataNode, InfrastructureService, Readiness } from "~/types/api";

const toneRing: Record<string, string> = {
  green: "border-emerald-200 bg-emerald-50/50",
  amber: "border-amber-200 bg-amber-50/60",
  red: "border-rose-200 bg-rose-50/60",
  slate: "border-slate-200 bg-slate-50",
};

const toneDot: Record<string, string> = {
  green: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-rose-500",
  slate: "bg-slate-400",
};

function NodeBox({ icon, title, subtitle, status, className }: { icon: ReactNode; title: string; subtitle: string; status: string | null | undefined; className?: string }) {
  const tone = healthTone(status);
  return (
    <div className={cn("flex min-w-[9rem] items-center gap-2.5 rounded-lg border px-3 py-2.5", toneRing[tone] ?? toneRing.slate, className)}>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-white text-slate-600 shadow-card">{icon}</div>
      <div className="min-w-0 leading-tight">
        <p className="flex items-center gap-1.5 truncate text-sm font-semibold text-slate-900">
          <span className={cn("h-2 w-2 shrink-0 rounded-full", toneDot[tone] ?? toneDot.slate)} />
          {title}
        </p>
        <p className="truncate text-xs text-slate-500">{subtitle}</p>
      </div>
    </div>
  );
}

function Connector({ label }: { label: string }) {
  return (
    <div className="flex flex-col items-center py-1">
      <div className="h-4 w-px bg-slate-300" />
      <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-500">{label}</span>
      <div className="h-4 w-px bg-slate-300" />
    </div>
  );
}

interface TopologyProps {
  readiness: Readiness | undefined;
  services: InfrastructureService[];
  dataNodes: DataNode[];
}

function dataNodeStatus(node: DataNode): string {
  if (!node.available) {
    return node.state === "Decommissioned" ? "Decommissioned" : "unavailable";
  }
  return node.state;
}

export function Topology({ dataNodes, readiness, services }: TopologyProps) {
  const service = (id: string) => services.find((item) => item.service_id === id);
  const checks = readiness?.checks;

  return (
    <div className="flex flex-col items-center">
      <NodeBox icon={<Monitor className="h-4 w-4" />} title="Web console" subtitle="React · Vite" status="ok" />
      <Connector label="REST · JWT" />
      <NodeBox icon={<Server className="h-4 w-4" />} title="FastAPI backend" subtitle="Routing & coordination" status={service("backend")?.health.status ?? (readiness ? "ok" : "unavailable")} />
      <div className="flex w-full flex-col items-stretch gap-6 pt-2 lg:flex-row">
        <div className="flex flex-col items-center lg:w-2/5">
          <Connector label="metadata" />
          <div className="w-full flex-1 rounded-xl border border-dashed border-slate-300 p-3">
            <p className="mb-2 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">MySQL fragments</p>
            <div className="flex flex-wrap justify-center gap-2">
              <NodeBox icon={<Database className="h-4 w-4 text-dbms1-600" />} title="DBMS1" subtitle="Beijing · science · daily" status={checks?.dbms1.status ?? service("dbms1")?.health.status} />
              <NodeBox icon={<Database className="h-4 w-4 text-dbms2-600" />} title="DBMS2" subtitle="Hong Kong · all articles" status={checks?.dbms2.status ?? service("dbms2")?.health.status} />
            </div>
          </div>
        </div>
        <div className="flex flex-col items-center lg:w-3/5">
          <Connector label="WebHDFS read / write" />
          <div className="w-full flex-1 rounded-xl border border-dashed border-slate-300 p-3">
            <p className="mb-2 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">Hadoop HDFS</p>
            <div className="flex flex-col items-center gap-2">
              <NodeBox icon={<Workflow className="h-4 w-4" />} title="NameNode" subtitle="Block map & metadata" status={checks?.namenode.status ?? service("namenode")?.health.status} />
              <div className="h-3 w-px bg-slate-300" />
              <div className="flex flex-wrap justify-center gap-2">
                {dataNodes.length === 0 ? <p className="text-xs text-slate-400">No DataNode reported</p> : null}
                {dataNodes.map((node) => (
                  <NodeBox key={node.name} icon={<HardDrive className="h-4 w-4" />} title={node.name.split(":")[0]} subtitle={node.state} status={dataNodeStatus(node)} />
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
