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

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Boxes, Database, HardDrive, Network, Pause, Play, Plus, RefreshCw, Server, ShieldAlert } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { Cluster as ClusterApi, Health } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { ConfirmDialog } from "~/components/ConfirmDialog";
import { Callout, ErrorState, LoadingState } from "~/components/Feedback";
import { Meter } from "~/components/Meter";
import { PageHeader } from "~/components/PageHeader";
import { Stat } from "~/components/Stat";
import { HealthBadge } from "~/components/Status";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { CLUSTER_REFRESH_INTERVAL } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { useToast } from "~/contexts/Toast";
import { decommissionBlocker } from "~/view/Cluster/decommission";
import { errorMessage } from "~/helpers/Errors";
import { formatBytes, formatNumber, formatPercent, formatTime, humanize, ratio } from "~/helpers/Format";
import type { ClusterOperation, DataNode, InfrastructureService, ObservationValue } from "~/types/api";

import { DataNodeCard, nodeId } from "./DataNodeCard";
import { OperationTracker, isTerminal } from "./OperationTracker";
import { Topology } from "./Topology";

type PendingAction = { kind: "decommission" | "recommission"; node: DataNode } | { kind: "add" };

function numberDetail(value: ObservationValue | undefined): number | null {
  return typeof value === "number" ? value : null;
}

const serviceColumns: Column<InfrastructureService>[] = [
  {
    key: "service",
    header: "Service",
    render: (service) => (
      <div>
        <p className="font-medium text-slate-900">{service.service_id}</p>
        <p className="text-xs text-slate-500">{service.role}</p>
      </div>
    ),
  },
  {
    key: "health",
    header: "Health check",
    render: (service) => (
      <div className="space-y-0.5">
        <HealthBadge status={service.health.status} />
        <p className="text-[11px] text-slate-400">{service.health.source}</p>
      </div>
    ),
  },
  {
    key: "container",
    header: "Container",
    render: (service) =>
      service.container.state ? (
        <div className="space-y-0.5">
          <HealthBadge status={service.container.health ?? service.container.state} label={humanize(service.container.state)} />
          {service.container.health ? <p className="text-[11px] text-slate-400">health: {service.container.health}</p> : null}
        </div>
      ) : (
        <span className="text-xs text-slate-400">Not observed</span>
      ),
  },
  { key: "cpu", header: "CPU", render: (service) => <span className="tabular-nums">{formatPercent(service.container.cpu_percent)}</span> },
  {
    key: "memory",
    header: "Memory",
    render: (service) =>
      service.container.memory_usage_bytes ? (
        <Meter
          className="w-32"
          value={ratio(service.container.memory_usage_bytes, service.container.memory_limit_bytes)}
          detail={formatBytes(service.container.memory_usage_bytes)}
        />
      ) : (
        <span className="text-slate-400">—</span>
      ),
  },
  { key: "restarts", header: "Restarts", render: (service) => <span className="tabular-nums">{formatNumber(service.container.restart_count)}</span> },
];

export default function Cluster() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { isAdmin } = useAuth();
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [operations, setOperations] = useState<ClusterOperation[]>([]);
  const [pending, setPending] = useState<PendingAction | null>(null);
  const knownStatuses = useRef(new Map<string, ClusterOperation["status"]>());
  const interval = autoRefresh ? CLUSTER_REFRESH_INTERVAL : false;

  const overview = useQuery({ queryKey: queryKeys.clusterOverview, queryFn: ClusterApi.overview, refetchInterval: interval });
  const dataNodes = useQuery({ queryKey: queryKeys.dataNodes, queryFn: ClusterApi.dataNodes, refetchInterval: interval });
  const readiness = useQuery({ queryKey: queryKeys.readiness, queryFn: Health.readiness, refetchInterval: interval });

  const busy = operations.some((operation) => !isTerminal(operation));

  const refresh = useMutation({
    mutationFn: ClusterApi.refreshDataNodes,
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.dataNodes, data);
      void overview.refetch();
      void readiness.refetch();
    },
    onError: (error) => toast.error("Refresh failed", errorMessage(error)),
  });

  const start = useMutation({
    mutationFn: (action: PendingAction) => {
      if (action.kind === "add") {
        return ClusterApi.addDataNode();
      }
      return action.kind === "decommission" ? ClusterApi.decommission(nodeId(action.node)) : ClusterApi.recommission(nodeId(action.node));
    },
    onSuccess: (operation) => {
      setPending(null);
      knownStatuses.current.set(operation.operation_id, operation.status);
      setOperations((current) => [operation, ...current]);
      toast.info(`${humanize(operation.operation)} queued`, `Target: ${operation.node_id}`);
    },
    onError: (error) => {
      setPending(null);
      toast.error("Operation refused", errorMessage(error));
    },
  });

  const handleOperationUpdate = useCallback(
    (operation: ClusterOperation) => {
      const previous = knownStatuses.current.get(operation.operation_id);
      if (previous === operation.status) {
        return;
      }
      knownStatuses.current.set(operation.operation_id, operation.status);
      setOperations((current) => current.map((item) => (item.operation_id === operation.operation_id ? operation : item)));
      if (!isTerminal(operation)) {
        return;
      }
      void queryClient.invalidateQueries({ queryKey: queryKeys.clusterOverview });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dataNodes });
      void queryClient.invalidateQueries({ queryKey: queryKeys.readiness });
      if (operation.status === "completed") {
        toast.success(`${humanize(operation.operation)} completed`, `${operation.node_id} confirmed by the NameNode.`);
      } else {
        toast.error(`${humanize(operation.operation)} ${operation.status}`, operation.error ?? undefined);
      }
    },
    [queryClient, toast],
  );

  if (overview.isPending && dataNodes.isPending) {
    return <LoadingState label="Collecting cluster observations…" />;
  }

  const nameNode = overview.data?.services.find((service) => service.service_id === "namenode");
  const nnDetails = nameNode?.metrics.details ?? {};
  const capacityTotal = numberDetail(nnDetails.capacity_total_bytes);
  const capacityUsed = numberDetail(nnDetails.capacity_used_bytes);
  const liveNodes = numberDetail(nnDetails.live_datanodes);
  const deadNodes = numberDetail(nnDetails.dead_datanodes);
  const nodes = dataNodes.data?.nodes ?? [];
  const infraServices = overview.data?.services.filter((service) => service.role !== "HDFS DataNode") ?? [];
  const blocker = decommissionBlocker(dataNodes.data);
  const replication = dataNodes.data?.replication_factor ?? null;
  const missingBlocks = dataNodes.data?.missing_blocks ?? numberDetail(nnDetails.missing_blocks);
  const underReplicated = dataNodes.data?.under_replicated_blocks ?? numberDetail(nnDetails.under_replicated_blocks);
  const safeMode = typeof nnDetails.safe_mode === "string" && nnDetails.safe_mode !== "" ? nnDetails.safe_mode : null;
  const managerDown = overview.data?.services.find((service) => service.service_id === "docker-manager")?.health.status !== "ok";

  return (
    <>
      <PageHeader
        title="Cluster & HDFS"
        description="Live observations combined from application health checks, NameNode and DataNode JMX, and the Docker Engine."
        actions={
          <>
            <span className="mr-1 text-xs text-slate-500">{overview.data ? `Collected ${formatTime(overview.data.collected_at)}` : null}</span>
            <Button variant="secondary" icon={autoRefresh ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />} onClick={() => setAutoRefresh((value) => !value)}>
              {autoRefresh ? "Live" : "Paused"}
            </Button>
            <Button variant="secondary" icon={<RefreshCw className="h-4 w-4" />} loading={refresh.isPending} onClick={() => refresh.mutate()}>
              Refresh
            </Button>
            {isAdmin ? (
              <Button icon={<Plus className="h-4 w-4" />} disabled={busy} onClick={() => setPending({ kind: "add" })}>
                Add DataNode
              </Button>
            ) : null}
          </>
        }
      />

      {overview.isError ? <ErrorState className="mb-6" error={overview.error} onRetry={() => void overview.refetch()} /> : null}
      {overview.data && managerDown ? (
        <Callout tone="warning" className="mb-6">
          The Docker manager is not reachable: container metrics are unavailable and DataNodes cannot be added or decommissioned. Start it with <code className="font-mono">./dev.sh manager</code>.
        </Callout>
      ) : null}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          label="Platform"
          icon={<Server className="h-4 w-4" />}
          value={overview.data ? <HealthBadge status={overview.data.status} label={overview.data.status === "ok" ? "All services healthy" : "Degraded"} /> : "—"}
          hint={`${infraServices.filter((service) => service.health.status === "ok").length} / ${infraServices.length} core services healthy`}
        />
        <Stat
          label="Live DataNodes"
          icon={<HardDrive className="h-4 w-4" />}
          value={
            <span>
              {formatNumber(liveNodes)}
              <span className="text-base font-normal text-slate-400"> / {formatNumber(nodes.length)}</span>
            </span>
          }
          hint={deadNodes ? <span className="text-rose-600">{deadNodes} dead</span> : `Expected ≥ ${formatNumber(readiness.data?.checks.datanodes.expected)}`}
        />
        <Stat label="HDFS capacity" icon={<Database className="h-4 w-4" />} value={formatBytes(capacityTotal)} hint={<Meter value={ratio(capacityUsed, capacityTotal)} detail={`${formatBytes(capacityUsed)} used`} />} />
        <Stat
          label="Blocks"
          icon={<Boxes className="h-4 w-4" />}
          value={formatNumber(numberDetail(nnDetails.total_blocks))}
          hint={
            <span className="flex flex-wrap gap-1.5">
              <Badge tone={missingBlocks ? "red" : "green"}>{formatNumber(missingBlocks)} missing</Badge>
              <Badge tone={underReplicated ? "amber" : "green"}>{formatNumber(underReplicated)} under-replicated</Badge>
            </span>
          }
        />
      </div>

      <div className="mb-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Topology" description="Every component of the distributed data center and its current state" icon={<Network className="h-4 w-4" />} />
          <CardBody className="py-6">
            <Topology readiness={readiness.data} services={overview.data?.services ?? []} dataNodes={nodes} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Readiness checks" description="GET /health/ready" icon={<ShieldAlert className="h-4 w-4" />} />
          <CardBody className="py-1">
            <dl className="divide-y divide-slate-100">
              {readiness.data
                ? Object.entries(readiness.data.checks).map(([name, check]) => (
                    <div key={name} className="flex items-center justify-between py-2.5">
                      <dt className="text-sm text-slate-700">
                        {name === "webhdfs" ? "WebHDFS" : name === "namenode" ? "NameNode" : name === "datanodes" ? "DataNodes" : name.toUpperCase()}
                        {check.live !== undefined ? <span className="ml-1.5 text-xs text-slate-400">{formatNumber(check.live)} live / {formatNumber(check.expected)} expected</span> : null}
                      </dt>
                      <dd>
                        <HealthBadge status={check.status} />
                      </dd>
                    </div>
                  ))
                : null}
              <div className="flex items-center justify-between py-2.5">
                <dt className="text-sm text-slate-700">Replication factor</dt>
                <dd className="text-sm font-semibold text-slate-900">{formatNumber(replication)}</dd>
              </div>
              <div className="flex items-center justify-between py-2.5">
                <dt className="text-sm text-slate-700">Pending replication</dt>
                <dd className="text-sm font-semibold text-slate-900">{formatNumber(numberDetail(nnDetails.pending_replication_blocks))}</dd>
              </div>
              <div className="flex items-start justify-between gap-4 py-2.5">
                <dt className="text-sm text-slate-700">Safe mode</dt>
                <dd className="text-right text-xs text-slate-600">{safeMode ?? <Badge tone="green">Off</Badge>}</dd>
              </div>
            </dl>
          </CardBody>
        </Card>
      </div>

      <div className="mb-6">
        <OperationTracker operations={operations} onUpdate={handleOperationUpdate} />
      </div>

      <div className="mb-3 flex items-end justify-between">
        <div>
          <h2 className="text-base font-semibold">DataNodes</h2>
          <p className="text-xs text-slate-500">Blocks are replicated {replication ?? "—"}× across these nodes. Decommissioning drains a node safely before stopping it.</p>
        </div>
        {dataNodes.data ? <span className="text-xs text-slate-500">NameNode view at {formatTime(dataNodes.data.refreshed_at)}</span> : null}
      </div>
      {isAdmin && blocker && !dataNodes.isError && (
        <p role="status" className="mb-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900">{blocker}</p>
      )}
      {dataNodes.isError ? (
        <Card className="mb-6">
          <ErrorState error={dataNodes.error} onRetry={() => void dataNodes.refetch()} />
        </Card>
      ) : (
        <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {nodes.map((node) => (
            <DataNodeCard
              key={node.name}
              node={node}
              isAdmin={isAdmin}
              busy={busy || (!!blocker && !!node.available && node.state === "In Service")}
              onDecommission={() => setPending({ kind: "decommission", node })}
              onRecommission={() => setPending({ kind: "recommission", node })}
            />
          ))}
        </div>
      )}

      <Card>
        <CardHeader title="Core services" description="Backend, Docker manager, NameNode and both MySQL fragments" icon={<Server className="h-4 w-4" />} />
        <Table columns={serviceColumns} rows={infraServices} rowKey={(service) => service.service_id} />
      </Card>

      <ConfirmDialog
        open={pending !== null}
        tone={pending?.kind === "decommission" ? "danger" : "primary"}
        loading={start.isPending}
        onClose={() => setPending(null)}
        onConfirm={() => {
          if (!pending) return;
          if (pending.kind === "decommission" && blocker) {
            setPending(null);
            toast.info("Decommission unavailable", blocker);
            return;
          }
          start.mutate(pending);
        }}
        title={pending?.kind === "add" ? "Add a DataNode" : pending?.kind === "decommission" ? `Decommission ${nodeId(pending.node)}` : pending ? `Recommission ${nodeId(pending.node)}` : ""}
        confirmLabel={pending?.kind === "add" ? "Add DataNode" : pending?.kind === "decommission" ? "Decommission" : "Recommission"}
        message={
          pending?.kind === "add"
            ? "The Docker manager starts the next free DataNode slot with its own persistent volume. The operation completes once the NameNode registers it."
            : pending?.kind === "decommission"
              ? `The node is added to dfs.hosts.exclude. HDFS re-replicates its blocks to the remaining nodes, then its container is stopped. The backend refuses if fewer than ${replication ?? "the required"} in-service nodes would remain.`
              : "The node is removed from the exclusion list and its container is started again with the same volume. Success requires a live In Service state."
        }
      />
    </>
  );
}
