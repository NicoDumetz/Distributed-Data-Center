// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : OperationTracker.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Loader2, ServerCog, XCircle } from "lucide-react";
import { useEffect, useMemo } from "react";

import { Cluster } from "~/api";
import { Card, CardHeader } from "~/components/Card";
import { OperationStatusBadge } from "~/components/Status";
import { OPERATION_POLL_INTERVAL } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { errorStatus } from "~/helpers/Errors";
import { formatTime, humanize } from "~/helpers/Format";
import type { ClusterOperation } from "~/types/api";

const TERMINAL_STATUSES = ["completed", "refused", "failed", "unavailable"];

export function isTerminal(operation: ClusterOperation): boolean {
  return TERMINAL_STATUSES.includes(operation.status);
}

interface OperationRowProps {
  initial: ClusterOperation;
  onUpdate: (operation: ClusterOperation) => void;
}

function OperationRow({ initial, onUpdate }: OperationRowProps) {
  const query = useQuery({
    queryKey: queryKeys.operation(initial.operation_id),
    queryFn: () => Cluster.operation(initial.operation_id),
    initialData: initial,
    refetchInterval: ({ state }) =>
      (state.data && isTerminal(state.data)) || errorStatus(state.error) === 404 ? false : OPERATION_POLL_INTERVAL,
  });
  const operation = useMemo<ClusterOperation>(() => {
    if (!query.error || isTerminal(query.data)) return query.data;
    if (errorStatus(query.error) === 404) {
      return { ...query.data, status: "unavailable", progress: "Operation no longer tracked", error: "Check the current DataNode state to verify the result." };
    }
    return { ...query.data, progress: "Status unavailable. Retrying…" };
  }, [query.data, query.error]);

  useEffect(() => {
    onUpdate(operation);
  }, [onUpdate, operation]);

  const icon = operation.status === "completed" ? (
    <CheckCircle2 className="h-5 w-5 text-emerald-500" />
  ) : isTerminal(operation) ? (
    <XCircle className="h-5 w-5 text-rose-500" />
  ) : (
    <Loader2 className="h-5 w-5 animate-spin text-brand-600" />
  );

  return (
    <li className="flex items-start gap-3 px-5 py-3">
      <div className="mt-0.5">{icon}</div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-sm font-medium text-slate-900">
            {humanize(operation.operation)} <span className="font-mono text-slate-600">{operation.node_id}</span>
          </p>
          <OperationStatusBadge status={operation.status} />
        </div>
        <p className="mt-0.5 text-xs text-slate-500">
          {operation.progress} · started {formatTime(operation.started_at)} · updated {formatTime(operation.updated_at)}
        </p>
        {operation.error ? <p className="mt-1 text-xs text-rose-600">{operation.error}</p> : null}
        {operation.result ? (
          <p className="mt-1 text-xs text-slate-500">
            NameNode reports <span className="font-medium text-slate-700">{String(operation.result.state)}</span>
            {operation.result.available !== undefined ? `, ${operation.result.available ? "live" : "not live"}` : ""}
          </p>
        ) : null}
      </div>
    </li>
  );
}

export function OperationTracker({ operations, onUpdate }: { operations: ClusterOperation[]; onUpdate: (operation: ClusterOperation) => void }) {
  if (operations.length === 0) {
    return null;
  }
  return (
    <Card>
      <CardHeader title="DataNode operations" description="Serialized by the backend and executed by the Docker manager; success is confirmed by the NameNode." icon={<ServerCog className="h-4 w-4" />} />
      <ul className="divide-y divide-slate-100">
        {operations.map((operation) => (
          <OperationRow key={operation.operation_id} initial={operation} onUpdate={onUpdate} />
        ))}
      </ul>
    </Card>
  );
}
