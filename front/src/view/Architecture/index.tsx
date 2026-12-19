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
import { Activity, BookOpen, FilePlus2, Loader2, Plus, UserPlus } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Cluster as ClusterApi, Health } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { ConfirmDialog } from "~/components/ConfirmDialog";
import { EmptyState } from "~/components/Feedback";
import { DbmsBadge } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { useToast } from "~/contexts/Toast";
import type { ActivityEvent } from "~/helpers/Activity";
import { subscribeActivity } from "~/helpers/Activity";
import { http } from "~/helpers/Api";
import { decommissionBlocker } from "~/view/Cluster/decommission";
import { errorMessage } from "~/helpers/Errors";
import type { ClusterOperation, CourseUser, DataNode, Fragment, Page, Article } from "~/types/api";
import { nodeId } from "~/view/Cluster/DataNodeCard";
import { OperationTracker, isTerminal } from "~/view/Cluster/OperationTracker";
import { ArticleFormModal } from "~/view/Articles/ArticleFormModal";
import { ReadFormModal } from "~/view/Reads/ReadFormModal";
import { UserFormModal } from "~/view/Users/UserFormModal";

import type { DiagramDataNode, NodeCondition } from "./Diagram";
import { Diagram } from "./Diagram";
import type { Box } from "./layout";
import { BLOCK_COLOR, CONTROL_COLOR, FRAGMENT_COLORS, REQUEST_COLOR, dataNodeBoxes, routes } from "./layout";
import { ReplicaControls } from "./ReplicaControls";
import { useReplica } from "./useReplica";
import { usePackets } from "./usePackets";

const topologyKey = [...queryKeys.dataNodes, "topology"] as const;
const DATANODE_REFRESH_INTERVAL = 3000;
const STORE_WINDOW = 45000;
const LOG_SIZE = 14;
const HOP = 550;

function dataNodeCondition(node: DataNode): NodeCondition {
  if (node.available === false || node.state === "Dead") {
    return "down";
  }
  switch (node.state) {
    case "In Service":
      return "ok";
    case "Decommission In Progress":
      return "warning";
    case "Decommissioned":
      return "idle";
    default:
      return "unknown";
  }
}

function dataNodeLabel(node: DataNode): string {
  if (node.available === false || node.state === "Dead") {
    return "Down";
  }
  return node.state === "Decommission In Progress" ? "Decommissioning" : node.state;
}

function checkCondition(status: string | undefined): NodeCondition {
  if (status === undefined) {
    return "unknown";
  }
  return status === "ok" ? "ok" : "down";
}

async function countQuietly<T>(path: string, params: Record<string, string>): Promise<number> {
  const { data } = await http.get<Page<T>>(path, { params: { ...params, limit: 1 }, trackActivity: false });
  return data.total;
}

async function fragmentCounts(): Promise<Record<Fragment, { users: number; articles: number }>> {
  const [beijing, hongkong, science, technology] = await Promise.all([
    countQuietly<CourseUser>("/catalog/users", { region: "Beijing" }),
    countQuietly<CourseUser>("/catalog/users", { region: "HongKong" }),
    countQuietly<Article>("/articles", { category: "science" }),
    countQuietly<Article>("/articles", { category: "technology" }),
  ]);
  return { dbms1: { users: beijing, articles: science }, dbms2: { users: hongkong, articles: science + technology } };
}

function formatDuration(milliseconds: number): string {
  return milliseconds < 1000 ? `${milliseconds} ms` : `${(milliseconds / 1000).toFixed(1)} s`;
}

function formatClock(timestamp: number): string {
  return new Date(timestamp).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function EventTargets({ event }: { event: ActivityEvent }) {
  switch (event.kind) {
    case "metadata":
      return (
        <>
          {event.fragments.map((fragment) => (
            <DbmsBadge key={fragment} fragment={fragment} />
          ))}
        </>
      );
    case "store":
      return (
        <>
          {event.fragments.map((fragment) => (
            <DbmsBadge key={fragment} fragment={fragment} />
          ))}
          <Badge tone="amber">HDFS write</Badge>
        </>
      );
    case "read":
      return <Badge tone="amber">HDFS read</Badge>;
    case "dbms3":
      return <Badge tone="blue">DBMS1 → DBMS3</Badge>;
    case "waiting":
      return <Badge tone="slate">API</Badge>;
    case "cluster":
      return <Badge tone="slate">Cluster</Badge>;
    case "replica":
      return (
        <>
          {event.nodes.map((node) => (
            <Badge key={node} tone="amber">
              {node}
            </Badge>
          ))}
        </>
      );
  }
}

export default function Architecture() {
  const { isAdmin } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const packets = usePackets();
  const { highlight, highlighted, positions, send, release } = packets;
  const { status: replica, action: replicaAction, animateReplica, showWrite } = useReplica(isAdmin, packets);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  const [modal, setModal] = useState<"user" | "article" | "read" | null>(null);
  const [pendingNode, setPendingNode] = useState<DiagramDataNode | null>(null);
  const [confirmAdd, setConfirmAdd] = useState(false);
  const [operations, setOperations] = useState<ClusterOperation[]>([]);
  const commands = useRef(new Map<string, { requestId: string; box?: Box; started: number }>());
  const [waiting, setWaiting] = useState<Record<string, string>>({});
  const storeExpectedUntil = useRef(0);
  const storeStartedAt = useRef(0);
  const previousNodes = useRef<Map<string, { blocks: number; condition: NodeCondition }> | null>(null);

  const counts = useQuery({ queryKey: ["architecture", "counts"], queryFn: fragmentCounts });
  const readiness = useQuery({ queryKey: queryKeys.readiness, queryFn: Health.readiness, refetchInterval: 5000 });
  const dataNodes = useQuery({ queryKey: topologyKey, queryFn: ClusterApi.topology, retry: 1, enabled: isAdmin, refetchInterval: DATANODE_REFRESH_INTERVAL });

  const diagramNodes = useMemo<DiagramDataNode[] | null>(
    () => (isAdmin ? (dataNodes.data?.nodes ?? []).map((node) => ({ node, id: nodeId(node), condition: dataNodeCondition(node), label: dataNodeLabel(node) })) : null),
    [dataNodes.data, isAdmin],
  );
  const boxes = useMemo(() => dataNodeBoxes(diagramNodes?.length ?? 0), [diagramNodes]);
  const boxById = useMemo(() => new Map((diagramNodes ?? []).map((item, index) => [item.id, boxes[index]] as const)), [boxes, diagramNodes]);
  const latest = useRef({ diagramNodes, boxById });
  latest.current = { diagramNodes, boxById };

  const fragmentTotals = useMemo<Record<Fragment, { users: number | null; articles: number | null }>>(
    () => counts.data ?? { dbms1: { users: null, articles: null }, dbms2: { users: null, articles: null } },
    [counts.data],
  );

  const refreshStorage = useCallback(
    (delays: number[]) => {
      delays.forEach((delay) => window.setTimeout(() => void queryClient.refetchQueries({ queryKey: topologyKey }, { cancelRefetch: false }), delay));
    },
    [queryClient],
  );

  const finishCommand = useCallback((key: string, success: boolean) => {
    const command = commands.current.get(key);
    if (!command) return;
    commands.current.delete(key);
    const color = success ? "#059669" : "#e11d48";
    let delay = release(command.requestId);
    if (command.box) {
      delay = send(routes.nameNodeToDataNode(command.box).reverse(), color, { delay, duration: 650 });
    }
    delay = send(routes.nameNodeToApi, color, { delay, duration: 400 });
    send(routes.apiToConsole, color, { delay, duration: HOP });
    highlight("console", color, delay + HOP);
  }, [highlight, release, send]);

  const animate = useCallback(
    (event: ActivityEvent) => {
      if (event.kind === "dbms3") {
        animateReplica(event);
        return;
      }
      if (event.kind === "replica") {
        return;
      }
      if (event.kind === "waiting" || event.kind === "cluster") {
        const { requestId, phase } = event;
        if (event.kind === "cluster" && !isAdmin) return;
        setWaiting((current) => {
          const next = { ...current };
          if (phase === "start") next[requestId] = event.label;
          else delete next[requestId];
          return next;
        });
        if (event.kind === "waiting") {
          if (phase === "start") {
            send(routes.consoleToApi, REQUEST_COLOR, { duration: 300, hold: requestId });
          } else {
            const delay = release(requestId);
            if (phase === "error") send(routes.apiToConsole, "#e11d48", { delay, duration: HOP });
          }
          return;
        }
        if (phase === "error") {
          finishCommand(requestId, false);
          return;
        }
        if (!commands.current.has(requestId)) {
          const box = event.nodeId ? latest.current.boxById.get(event.nodeId) : undefined;
          commands.current.set(requestId, { requestId, box, started: event.at - event.durationMs });
          highlight("console", REQUEST_COLOR, 0, 500);
          send(routes.consoleToApi, REQUEST_COLOR, { duration: HOP });
          highlight("api", REQUEST_COLOR, HOP, 500);
          send(routes.apiToNameNode, CONTROL_COLOR, { delay: HOP, duration: 400, hold: box ? undefined : requestId });
          highlight("namenode", CONTROL_COLOR, HOP + 400);
          if (box) {
            send(routes.nameNodeToDataNode(box), BLOCK_COLOR, { delay: HOP + 400, duration: 650, hold: requestId });
            highlight(`datanode:${event.nodeId}`, BLOCK_COLOR, HOP + 1050);
          }
        }
        if (event.result) {
          const operation = event.result;
          const command = commands.current.get(requestId)!;
          commands.current.delete(requestId);
          commands.current.set(operation.operation_id, command);
          setOperations((current) => [operation, ...current]);
        }
        return;
      }
      const hop = event.fromApi ? 0 : HOP;
      if (!event.fromApi) {
        highlight("console", REQUEST_COLOR, 0, 500);
        send(routes.consoleToApi, REQUEST_COLOR, { duration: hop });
      }
      highlight("api", REQUEST_COLOR, hop, 700);
      if (event.kind === "metadata") {
        event.fragments.forEach((fragment) => {
          send(routes.apiToDatabase(fragment), FRAGMENT_COLORS[fragment], { delay: hop, duration: 850 });
          highlight(fragment, FRAGMENT_COLORS[fragment], hop + 850, 1000);
        });
        if (event.method !== "get") {
          if (event.resource === "be-read" || (event.resource === "article" && event.fragments.includes("dbms1"))) {
            showWrite(hop + 850);
          }
          void queryClient.invalidateQueries({ queryKey: ["architecture", "counts"] });
        }
        return;
      }
      if (event.kind === "store") {
        if (event.fragments.includes("dbms1")) showWrite(hop + 850);
        event.fragments.forEach((fragment) => {
          send(routes.apiToDatabase(fragment), FRAGMENT_COLORS[fragment], { delay: hop, duration: 850 });
          highlight(fragment, FRAGMENT_COLORS[fragment], hop + 850, 1000);
        });
        send(routes.apiToNameNode, CONTROL_COLOR, { delay: hop, duration: 500 });
        highlight("namenode", CONTROL_COLOR, hop + 500, 800);
        if (event.files > 0) {
          storeExpectedUntil.current = Date.now() + STORE_WINDOW;
          storeStartedAt.current = storeStartedAt.current > Date.now() - STORE_WINDOW ? storeStartedAt.current : event.at;
          refreshStorage([800, 2500, 5000]);
        }
        return;
      }
      if (event.kind === "read") {
        send(routes.apiToNameNode, CONTROL_COLOR, { delay: hop, duration: 500 });
        highlight("namenode", CONTROL_COLOR, hop + 500, 700);
        const sources = (latest.current.diagramNodes ?? []).filter((item) => item.condition === "ok" && (item.node.block_count ?? 0) > 0).slice(0, 2);
        sources.forEach((item, index) => {
          const box = latest.current.boxById.get(item.id);
          if (box) {
            highlight(`datanode:${item.id}`, BLOCK_COLOR, hop + 500 + index * 150, 800);
            send(routes.dataNodeToApi(box), BLOCK_COLOR, { delay: hop + 650 + index * 150, duration: 800 });
          }
        });
        send(routes.apiToConsole, BLOCK_COLOR, { delay: hop + 1550, duration: HOP });
        return;
      }
    },
    [animateReplica, finishCommand, highlight, isAdmin, queryClient, refreshStorage, release, send, showWrite],
  );

  const log = useCallback((event: ActivityEvent) => setEvents((current) => [event, ...current].slice(0, LOG_SIZE)), []);

  useEffect(
    () =>
      subscribeActivity((event) => {
        if ((event.kind === "cluster" || event.kind === "dbms3") && !isAdmin) return;
        if (event.kind === "dbms3") {
          if (event.phase !== "start") log(event);
        } else if (event.kind !== "waiting" && event.kind !== "cluster") log(event);
        else if (event.phase === "error") log({ ...event, label: `${event.label} failed` });
        animate(event);
      }),
    [animate, isAdmin, log],
  );

  useEffect(() => {
    if (!diagramNodes || !dataNodes.data) {
      return;
    }
    const next = new Map(diagramNodes.map((item) => [item.id, { blocks: item.node.block_count ?? 0, condition: item.condition }]));
    const previous = previousNodes.current;
    previousNodes.current = next;
    if (!previous) {
      return;
    }
    const gains: { id: string; box: Box; delta: number }[] = [];
    const sources: Box[] = [];
    let shrinking = false;
    diagramNodes.forEach((item) => {
      const box = boxById.get(item.id);
      const before = previous.get(item.id);
      if (!box || !before) {
        return;
      }
      const delta = (item.node.block_count ?? 0) - before.blocks;
      if (delta > 0) {
        gains.push({ id: item.id, box, delta });
      } else if (delta < 0 || item.condition !== "ok") {
        sources.push(box);
        shrinking = shrinking || delta < 0;
      }
      if (before.condition !== item.condition) {
        highlight(`datanode:${item.id}`, item.condition === "down" ? "#e11d48" : "#f59e0b", 0, 1600);
      }
    });
    if (gains.length === 0) {
      return;
    }
    const replicas = gains.reduce((total, gain) => total + gain.delta, 0);
    const placed = gains.map((gain) => gain.id);
    if (Date.now() < storeExpectedUntil.current && !shrinking) {
      log({ id: `replica-${Date.now()}`, at: Date.now(), kind: "replica", label: `${replicas} block replica${replicas === 1 ? "" : "s"} reported by the NameNode`, nodes: placed, durationMs: Date.now() - storeStartedAt.current });
      storeStartedAt.current = 0;
      gains.forEach((gain, index) => {
        const route = index === 0 ? routes.apiToDataNode(gain.box) : routes.dataNodeToDataNode(gains[index - 1].box, gain.box);
        for (let dot = 0; dot < Math.min(gain.delta, 3); dot += 1) {
          send(route, BLOCK_COLOR, { delay: index * 750 + dot * 140, duration: 750 });
        }
        highlight(`datanode:${gain.id}`, BLOCK_COLOR, index * 750 + 750, 900);
      });
      return;
    }
    if (sources.length === 0) {
      return;
    }
    log({ id: `replica-${Date.now()}`, at: Date.now(), kind: "replica", label: `Re-replication: ${replicas} replica${replicas === 1 ? "" : "s"} copied`, nodes: placed, durationMs: 0 });
    gains.forEach((gain, index) => {
      const source = sources[index % sources.length];
      for (let dot = 0; dot < Math.min(gain.delta, 4); dot += 1) {
        send(routes.dataNodeToDataNode(source, gain.box), BLOCK_COLOR, { delay: index * 300 + dot * 160, duration: 1100 });
      }
      highlight(`datanode:${gain.id}`, BLOCK_COLOR, index * 300 + 1100, 900);
    });
  }, [boxById, dataNodes.data, diagramNodes, highlight, log, send]);

  const nodeAction = useMutation({
    mutationFn: (item: DiagramDataNode) => (item.condition === "ok" ? ClusterApi.decommission(item.id) : ClusterApi.recommission(item.id)),
    onMutate: () => setPendingNode(null),
    onError: (error) => toast.error("Cluster operation refused", errorMessage(error)),
  });

  const addNode = useMutation({
    mutationFn: ClusterApi.addDataNode,
    onMutate: () => setConfirmAdd(false),
    onError: (error) => toast.error("Cluster operation refused", errorMessage(error)),
  });
  const activeOperation = operations.find((operation) => !isTerminal(operation));
  const operationRunning = !!activeOperation || nodeAction.isPending || addNode.isPending || commands.current.size > 0;

  const updateOperation = useCallback((operation: ClusterOperation) => {
    const command = commands.current.get(operation.operation_id);
    if (!command) return;
    setOperations((current) => current.map((item) => (item.operation_id === operation.operation_id ? operation : item)));
    if (isTerminal(operation)) {
      finishCommand(operation.operation_id, operation.status === "completed");
      const at = Date.now();
      log({
        id: operation.operation_id, at, kind: "cluster", phase: "accepted", requestId: command.requestId,
        label: `${operation.operation} ${operation.node_id} · ${operation.status}`,
        nodeId: operation.node_id, durationMs: at - command.started,
      });
      refreshStorage([0, 4000]);
    }
  }, [finishCommand, log, refreshStorage]);

  const blocker = decommissionBlocker(dataNodes.data);
  const decommissioning = pendingNode?.condition === "ok";

  return (
    <div>
      <PageHeader
        title="Live architecture"
        description="Every request sent by this console is drawn as it happens: users and reads go to the DBMS of their region, science articles go to both primary databases and any active DBMS3 replica, files become HDFS blocks replicated across DataNodes. Actions made in other tabs are shown too."
        actions={
          <>
            <Button variant="secondary" icon={<UserPlus className="h-4 w-4" />} onClick={() => setModal("user")}>
              New user
            </Button>
            <Button variant="secondary" icon={<FilePlus2 className="h-4 w-4" />} onClick={() => setModal("article")}>
              New article
            </Button>
            <Button icon={<BookOpen className="h-4 w-4" />} onClick={() => setModal("read")}>
              Record read
            </Button>
            {isAdmin ? (
              <Button variant="secondary" icon={<Plus className="h-4 w-4" />} disabled={operationRunning} onClick={() => setConfirmAdd(true)}>
                Add DataNode
              </Button>
            ) : null}
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-6">
          <Card>
            {isAdmin && <ReplicaControls status={replica.data} action={replicaAction} error={replica.isError} retry={() => void replica.refetch()} />}
            <CardBody className="px-3 py-3 sm:px-4">
              <Diagram
                replica={isAdmin ? replica.data : undefined}
                replicaAction={replicaAction}
                apiCondition={readiness.isError ? "down" : "ok"}
                databaseConditions={{ dbms1: checkCondition(readiness.data?.checks.dbms1.status), dbms2: checkCondition(readiness.data?.checks.dbms2.status) }}
                nameNodeCondition={checkCondition(readiness.data?.checks.namenode.status)}
                counts={fragmentTotals}
                dataNodes={diagramNodes}
                nodeStatus={dataNodes.isPending ? "loading" : dataNodes.isError ? "error" : "ready"}
                replication={dataNodes.data?.replication_factor ?? null}
                underReplicated={dataNodes.data?.under_replicated_blocks ?? null}
                positions={positions}
                highlighted={highlighted}
                onDataNodeClick={isAdmin && !operationRunning ? (item) => {
                  if (item.condition === "ok" && blocker) {
                    toast.info("Decommission unavailable", blocker);
                    return;
                  }
                  setPendingNode(item);
                } : undefined}
              />
              {isAdmin && blocker && !operationRunning && !dataNodes.isError && (
                <p role="status" className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900">{blocker}</p>
              )}
              {isAdmin && dataNodes.isError && (
                <div role="alert" className="flex items-center justify-center gap-3 py-2 text-sm text-rose-700">
                  {dataNodes.data ? "DataNode refresh failed. Showing the last known state." : "Could not reach the NameNode."}
                  <button className="underline" disabled={dataNodes.isFetching} onClick={() => void dataNodes.refetch()}>Retry</button>
                </div>
              )}
              {(activeOperation || Object.keys(waiting).length > 0) && (
                <div role="status" className="flex items-center gap-2 rounded-lg bg-slate-50 px-4 py-3 text-sm text-slate-700">
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-brand-600" />
                  {activeOperation
                    ? `${activeOperation.operation} ${activeOperation.node_id} · ${activeOperation.progress}`
                    : `${Object.values(waiting).join(", ")} · Waiting for response…`}
                </div>
              )}
            </CardBody>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: REQUEST_COLOR }} /> API request
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: FRAGMENT_COLORS.dbms1 }} /> DBMS1 query
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: FRAGMENT_COLORS.dbms2 }} /> DBMS2 query
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: CONTROL_COLOR }} /> NameNode call
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: BLOCK_COLOR }} /> HDFS block
              </span>
              {isAdmin ? <span className="ml-auto">{operationRunning ? "Cluster operation in progress" : blocker ? "Click an excluded DataNode to recommission it." : "Click a DataNode to decommission or recommission it."}</span> : null}
            </div>
          </Card>
          <OperationTracker operations={operations} onUpdate={updateOperation} />
        </div>

        <Card className="self-start">
          <CardHeader title="Request log" description="Real calls, newest first" icon={<Activity className="h-4 w-4" />} />
          {events.length === 0 ? (
            <EmptyState title="Waiting for activity" description="Create a user or an article, record a read, or browse the data in another tab." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {events.map((event) => (
                <li key={event.id} className="animate-fade-in px-5 py-3">
                  <div className="flex items-baseline justify-between gap-3">
                    <p className="text-sm font-medium text-slate-900">{event.label}</p>
                    <span className="shrink-0 font-mono text-[11px] text-slate-400">{formatClock(event.at)}</span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <EventTargets event={event} />
                    {event.durationMs > 0 ? <span className="ml-auto font-mono text-[11px] text-slate-400">{formatDuration(event.durationMs)}</span> : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <UserFormModal open={modal === "user"} onClose={() => setModal(null)} />
      <ArticleFormModal open={modal === "article"} onClose={() => setModal(null)} />
      <ReadFormModal open={modal === "read"} onClose={() => setModal(null)} />
      <ConfirmDialog
        open={pendingNode !== null}
        tone={decommissioning ? "danger" : "primary"}
        loading={nodeAction.isPending}
        title={pendingNode ? `${decommissioning ? "Decommission" : "Recommission"} ${pendingNode.id}` : ""}
        confirmLabel={decommissioning ? "Decommission" : "Recommission"}
        message={
          decommissioning
            ? "HDFS stops placing new blocks on this node and copies its replicas to the other DataNodes. Watch the block counters move on the diagram."
            : "The node is brought back into service and becomes a target for new block replicas again."
        }
        onConfirm={() => {
          if (!pendingNode) return;
          if (decommissioning && blocker) {
            setPendingNode(null);
            toast.info("Decommission unavailable", blocker);
            return;
          }
          nodeAction.mutate(pendingNode);
        }}
        onClose={() => setPendingNode(null)}
      />
      <ConfirmDialog
        open={confirmAdd}
        tone="primary"
        loading={addNode.isPending}
        title="Add a DataNode"
        confirmLabel="Add DataNode"
        message="The docker-manager starts a new DataNode container. It joins the cluster, appears on the diagram and becomes a target for new block replicas."
        onConfirm={() => addNode.mutate()}
        onClose={() => setConfirmAdd(false)}
      />
    </div>
  );
}
