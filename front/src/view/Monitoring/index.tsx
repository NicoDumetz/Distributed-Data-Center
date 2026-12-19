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

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CopyPlus, Database, HardDrive, ShieldAlert, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Monitoring as MonitoringApi } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { ConfirmDialog } from "~/components/ConfirmDialog";
import { Callout, ErrorState, LoadingState } from "~/components/Feedback";
import { Meter } from "~/components/Meter";
import { DbmsBadge } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Stat } from "~/components/Stat";
import { MONITORING_REFRESH_INTERVAL } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { formatBytes, formatDateTime, formatDuration, formatNumber, ratio } from "~/helpers/Format";
import { FRAGMENT_LABELS } from "~/helpers/Placement";
import type { BulkLoadStatus, DbmsRetirement, DbmsSnapshot, Fragment, StandbyStatus } from "~/types/api";

const RATE_KEYS = [
  { key: "Questions", label: "Queries/s" },
  { key: "Com_select", label: "SELECT/s" },
  { key: "Com_insert", label: "INSERT/s" },
  { key: "Com_update", label: "UPDATE/s" },
] as const;

type Rates = Record<string, number | null>;

function useWorkloadRates(snapshots: DbmsSnapshot[] | undefined): Record<string, Rates> {
  const previous = useRef<Record<string, { at: number; values: Record<string, number> }>>({});
  const [rates, setRates] = useState<Record<string, Rates>>({});

  useEffect(() => {
    if (!snapshots) {
      return;
    }
    const next: Record<string, Rates> = {};
    snapshots.forEach((snapshot) => {
      const values = snapshot.workload.values;
      if (!values || !snapshot.observed_at) {
        return;
      }
      const at = new Date(snapshot.observed_at).getTime();
      const before = previous.current[snapshot.id];
      const seconds = before ? (at - before.at) / 1000 : 0;
      next[snapshot.id] = Object.fromEntries(RATE_KEYS.map(({ key }) => [key, before && seconds > 0 ? Math.max(0, (values[key] - before.values[key]) / seconds) : null]));
      previous.current[snapshot.id] = { at, values };
    });
    setRates(next);
  }, [snapshots]);

  return rates;
}

function DbmsCard({ snapshot, rates }: { snapshot: DbmsSnapshot; rates: Rates | undefined }) {
  const values = snapshot.workload.values;
  const totalBytes = snapshot.tables.reduce((sum, table) => sum + (table.data_bytes ?? 0) + (table.index_bytes ?? 0), 0);
  return (
    <Card>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <DbmsBadge fragment={snapshot.id} />
            <span className="font-mono text-xs font-normal text-slate-500">
              {snapshot.host}:{snapshot.port}
            </span>
          </span>
        }
        actions={snapshot.status === "ok" ? <Badge tone="green" dot>Online</Badge> : <Badge tone="red" dot>{snapshot.error_type ?? "Unavailable"}</Badge>}
      />
      <CardBody className="space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {RATE_KEYS.map(({ key, label }) => (
            <div key={key} className="rounded-lg border border-slate-200 px-3 py-2">
              <p className="text-xs text-slate-500">{label}</p>
              <p className="text-lg font-semibold tabular-nums text-slate-900">{rates?.[key] === null || rates?.[key] === undefined ? "…" : rates[key]!.toFixed(1)}</p>
            </div>
          ))}
        </div>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Uptime</dt>
            <dd className="tabular-nums">{formatDuration(values?.Uptime ?? null)}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Connections</dt>
            <dd className="tabular-nums">{formatNumber(values?.Threads_connected ?? null)}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Slow queries</dt>
            <dd className="tabular-nums">{formatNumber(values?.Slow_queries ?? null)}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Data + index</dt>
            <dd className="tabular-nums">{formatBytes(totalBytes)}</dd>
          </div>
        </dl>
        <p className="text-xs text-slate-400">Rates from SHOW GLOBAL STATUS deltas, sampled every {MONITORING_REFRESH_INTERVAL / 1000} s.</p>
      </CardBody>
    </Card>
  );
}

function StandbyCard({ status, onPromote }: { status: StandbyStatus; onPromote: (fragment: Fragment) => void }) {
  const healthy = status.io_running === "Yes" && status.sql_running === "Yes";
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-2 text-sm font-medium text-slate-900">
          <DbmsBadge fragment={status.dbms_id} /> standby
        </span>
        {status.status === "unavailable" ? <Badge tone="slate">Not running</Badge> : healthy ? <Badge tone="green" dot>Replicating</Badge> : <Badge tone="amber" dot>Degraded</Badge>}
      </div>
      {status.status === "unavailable" ? (
        <p className="mt-3 text-xs text-slate-500">No standby reachable ({status.error_type ?? "not configured"}). Start it with ./dev.sh standby.</p>
      ) : (
        <>
          <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Source</dt>
              <dd className="font-mono text-xs">{status.source_host ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Lag</dt>
              <dd className="tabular-nums">{status.seconds_behind_source === null || status.seconds_behind_source === undefined ? "—" : `${status.seconds_behind_source} s`}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">IO / SQL threads</dt>
              <dd>
                {status.io_running ?? "—"} / {status.sql_running ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Read only</dt>
              <dd>{status.read_only === null ? "—" : status.read_only ? "Yes" : "No"}</dd>
            </div>
          </dl>
          <Button className="mt-4 w-full" size="sm" variant="secondary" icon={<ShieldAlert className="h-3.5 w-3.5" />} disabled={!healthy} onClick={() => onPromote(status.dbms_id)}>
            Promote to primary
          </Button>
        </>
      )}
      {status.automatic_failover ? <Callout tone="warning">Automatic failover blocked: {status.automatic_failover.reason}</Callout> : null}
    </div>
  );
}

function ReconciliationCard() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const report = useQuery({ queryKey: queryKeys.reconciliation, queryFn: MonitoringApi.reconciliation, enabled: false });
  const [orphan, setOrphan] = useState<string | null>(null);
  const reconcile = useMutation({ mutationFn: MonitoringApi.reconciliation, onSuccess: (value) => queryClient.setQueryData(queryKeys.reconciliation, value), onError: (error) => toast.error("Reconciliation failed", errorMessage(error)) });
  const repair = useMutation({
    mutationFn: (path: string) => MonitoringApi.deleteOrphan(path),
    onSuccess: async () => {
      setOrphan(null);
      await queryClient.invalidateQueries({ queryKey: queryKeys.reconciliation });
      toast.success("Orphan removed", "Only the confirmed HDFS file and its checksum record were removed.");
    },
    onError: (error) => toast.error("Repair refused", errorMessage(error)),
  });
  const value = report.data;
  const list = (title: string, items: string[], canDelete = false) => (
    <section>
      <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title} · {items.length}</h4>
      {items.length ? <ul className="mt-2 max-h-32 space-y-1 overflow-auto">{items.slice(0, 20).map((path) => <li key={path} className="flex items-center gap-2 text-xs"><code className="min-w-0 flex-1 truncate">{path}</code>{canDelete ? <Button size="sm" variant="secondary" onClick={() => setOrphan(path)}>Delete…</Button> : null}</li>)}</ul> : <p className="mt-1 text-xs text-slate-400">None</p>}
      {items.length > 20 ? <p className="mt-1 text-xs text-slate-400">Showing 20 of {items.length}</p> : null}
    </section>
  );
  return (
    <>
      <Card>
        <CardHeader title="MySQL–HDFS reconciliation" description="Read-only comparison; repairs are selected and confirmed one path at a time." icon={<HardDrive className="h-4 w-4" />} actions={<Button size="sm" loading={reconcile.isPending} onClick={() => reconcile.mutate()}>Run simulation</Button>} />
        <CardBody className="space-y-4">
          {report.isError ? <ErrorState error={report.error} /> : null}
          {value ? <><p className="text-xs text-slate-500">{value.note} References: {formatNumber(value.references)} · HDFS files: {formatNumber(value.hdfs_files)}</p><div className="grid gap-4 md:grid-cols-2">{list("Missing files", value.missing)}{list("Unreferenced files", value.unreferenced, true)}{list("Checksum mismatches", value.checksum_mismatches)}{list("Without checksum record", value.without_checksum_record)}</div></> : <p className="text-sm text-slate-500">Run a simulation to inspect current references and HDFS inventory.</p>}
        </CardBody>
      </Card>
      <ConfirmDialog open={orphan !== null} title="Delete this unreferenced HDFS file?" confirmLabel="Delete this file" loading={repair.isPending} message={<span>This exact path will be checked again and deleted only if still unreferenced: <code className="break-all">{orphan}</code>. No volume is affected.</span>} onConfirm={() => orphan && repair.mutate(orphan)} onClose={() => setOrphan(null)} />
    </>
  );
}

function CourseLoadCard() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const load = useQuery({ queryKey: queryKeys.courseLoad, queryFn: MonitoringApi.loadStatus, refetchInterval: (query) => query.state.data && ["queued", "running"].includes(query.state.data.status) ? MONITORING_REFRESH_INTERVAL : false });
  const resume = useMutation({ mutationFn: MonitoringApi.resumeLoad, onSuccess: (state) => queryClient.setQueryData(queryKeys.courseLoad, state), onError: (error) => toast.error("Dataset load refused", errorMessage(error)) });
  const state = load.data as BulkLoadStatus | undefined;
  const running = state?.status === "queued" || state?.status === "running";
  return <Card><CardHeader title="Course dataset load" description="Resumes from the last persisted table or verified HDFS file checkpoint." icon={<Database className="h-4 w-4" />} actions={<Button size="sm" loading={resume.isPending} disabled={!state?.configured || running || state?.status === "completed"} onClick={() => resume.mutate()}>{state?.status === "failed" ? "Resume load" : state?.status === "completed" ? "Completed" : "Start load"}</Button>} /><CardBody className="space-y-3">{load.isError ? <ErrorState error={load.error} /> : null}{state?.configured === false ? <Callout tone="warning">{state.reason}</Callout> : <><div className="flex items-center gap-2"><Badge tone={state?.status === "completed" ? "green" : state?.status === "failed" ? "red" : running ? "blue" : "slate"} dot>{state?.status ?? "Loading status"}</Badge><span className="text-sm text-slate-600">{state?.checkpoint.stage ?? "No checkpoint yet"}</span></div>{state?.error_type ? <Callout tone="danger">Last attempt stopped with {state.error_type}. Resume retries unfinished work.</Callout> : null}<p className="break-all text-xs text-slate-400">Load ID: {state?.load_id ?? "—"}</p></>}</CardBody></Card>;
}

function ExpansionCard() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const monitoring = useQuery({ queryKey: queryKeys.databases, queryFn: MonitoringApi.databases });
  const [retirement, setRetirement] = useState<DbmsRetirement | null>(null);
  const dbms3 = monitoring.data?.registered_additional_dbms.find((item) => item.dbms_id === "DBMS3") ?? null;
  const active = dbms3?.state === "ACTIVE";

  const expand = useMutation({
    mutationFn: MonitoringApi.expand,
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.databases });
      toast.success("DBMS3 added", `${formatNumber(result.counts.articles ?? 0)} science articles and ${formatNumber(result.counts.be_read ?? 0)} Be-Read rows copied and verified.`);
    },
    onError: (error) => toast.error("DBMS3 expansion refused", errorMessage(error)),
  });

  const simulate = useMutation({
    mutationFn: () => MonitoringApi.retire("DBMS3", true),
    onSuccess: setRetirement,
    onError: (error) => toast.error("Retirement check failed", errorMessage(error)),
  });

  const retire = useMutation({
    mutationFn: () => MonitoringApi.retire("DBMS3", false),
    onSuccess: async () => {
      setRetirement(null);
      await queryClient.invalidateQueries({ queryKey: queryKeys.databases });
      toast.success("DBMS3 retired", "Removed from the registry. Its server and data were kept.");
    },
    onError: (error) => toast.error("Retirement refused", errorMessage(error)),
  });

  return (
    <Card>
      <CardHeader title="Add or drop a DBMS" description="DBMS3 joins as a verified science replica" icon={<CopyPlus className="h-4 w-4" />} />
      <CardBody className="space-y-4">
        {dbms3 ? (
          <div className="rounded-lg border border-slate-200 p-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-medium text-slate-900">DBMS3</span>
              <Badge tone={active ? "green" : "slate"} dot>
                {active ? "Active" : "Retired"}
              </Badge>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2">
              <div>
                <dt className="text-xs text-slate-500">Endpoint</dt>
                <dd className="font-mono text-xs">
                  {dbms3.host}:{dbms3.port}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Role</dt>
                <dd className="text-xs">{dbms3.role}</dd>
              </div>
              <div className="col-span-2">
                <dt className="text-xs text-slate-500">Updated</dt>
                <dd className="text-xs">{formatDateTime(dbms3.updated_at)}</dd>
              </div>
            </dl>
          </div>
        ) : (
          <p className="text-sm text-slate-500">Only DBMS1 and DBMS2 are registered.</p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button icon={<CopyPlus className="h-4 w-4" />} loading={expand.isPending} disabled={active} onClick={() => expand.mutate()}>
            {dbms3 && !active ? "Re-add DBMS3" : "Add DBMS3"}
          </Button>
          <Button variant="secondary" icon={<Trash2 className="h-4 w-4" />} loading={simulate.isPending} disabled={!active} onClick={() => simulate.mutate()}>
            Drop DBMS3
          </Button>
        </div>
        <p className="text-xs text-slate-500">DBMS1 and DBMS2 hold unique fragments and cannot be dropped. Dropping DBMS3 is checked first: the replica must match DBMS1 byte for byte.</p>
      </CardBody>
      <ConfirmDialog
        open={retirement !== null}
        title="Drop DBMS3"
        confirmLabel="Drop DBMS3"
        loading={retire.isPending}
        message={
          retirement ? (
            <span>
              Simulation passed: {formatNumber(retirement.verified_articles)} science articles and {formatNumber(retirement.verified_aggregates)} Be-Read rows match DBMS1. DBMS3 leaves the registry; its server and data are kept.
            </span>
          ) : null
        }
        onConfirm={() => retire.mutate()}
        onClose={() => setRetirement(null)}
      />
    </Card>
  );
}

function HdfsCard() {
  const hdfs = useQuery({ queryKey: queryKeys.hdfs, queryFn: MonitoringApi.hdfs, refetchInterval: MONITORING_REFRESH_INTERVAL });
  const metrics = hdfs.data?.metrics ?? null;
  return (
    <Card>
      <CardHeader title="HDFS" description="NameNode JMX" icon={<HardDrive className="h-4 w-4" />} actions={hdfs.data ? <Badge tone={hdfs.data.status === "ok" ? "green" : "red"} dot>{hdfs.data.status === "ok" ? "Online" : "Unavailable"}</Badge> : null} />
      <CardBody className="space-y-4">
        {hdfs.isError ? <ErrorState error={hdfs.error} /> : null}
        <Meter value={ratio(metrics?.capacity_used_bytes, metrics?.capacity_total_bytes)} label="Capacity used" detail={`${formatBytes(metrics?.capacity_used_bytes)} of ${formatBytes(metrics?.capacity_total_bytes)}`} />
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Live DataNodes" value={formatNumber(metrics?.live_datanodes)} />
          <Stat label="Blocks" value={formatNumber(metrics?.total_blocks)} />
          <Stat label="Under-replicated" value={formatNumber(metrics?.under_replicated_blocks)} />
          <Stat label="Missing" value={formatNumber(metrics?.missing_blocks)} />
        </div>
        {metrics?.safe_mode ? <Callout tone="warning">NameNode is in safe mode: writes are refused until it leaves it.</Callout> : null}
      </CardBody>
    </Card>
  );
}

export default function Monitoring() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [promoting, setPromoting] = useState<Fragment | null>(null);
  const monitoring = useQuery({ queryKey: queryKeys.databases, queryFn: MonitoringApi.databases, refetchInterval: MONITORING_REFRESH_INTERVAL });
  const standby = useQuery({ queryKey: queryKeys.standby, queryFn: MonitoringApi.standby, refetchInterval: MONITORING_REFRESH_INTERVAL * 2 });
  const rates = useWorkloadRates(monitoring.data?.dbms);

  const promote = useMutation({
    mutationFn: (fragment: Fragment) => MonitoringApi.promote(fragment),
    onSuccess: async (result) => {
      setPromoting(null);
      await queryClient.invalidateQueries({ queryKey: queryKeys.standby });
      toast.success(`${FRAGMENT_LABELS[result.dbms_id]} standby promoted`, result.next_step);
    },
    onError: (error) => toast.error("Promotion refused", errorMessage(error)),
  });

  return (
    <>
      <PageHeader title="Monitoring" description="Health, workload and size of every DBMS, hot-standby replication, DBMS expansion and HDFS capacity. Refreshed every few seconds." />

      {monitoring.isPending ? (
        <LoadingState />
      ) : monitoring.isError ? (
        <ErrorState error={monitoring.error} onRetry={() => void monitoring.refetch()} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {monitoring.data.dbms.map((snapshot) => (
            <DbmsCard key={snapshot.id} snapshot={snapshot} rates={rates[snapshot.id]} />
          ))}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Hot standby" description="MySQL GTID replicas of DBMS1 and DBMS2" icon={<Database className="h-4 w-4" />} />
          <CardBody>
            {standby.isPending ? (
              <LoadingState />
            ) : standby.isError ? (
              <ErrorState error={standby.error} />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {standby.data.map((status) => (
                  <StandbyCard key={status.dbms_id} status={status} onPromote={setPromoting} />
                ))}
              </div>
            )}
          </CardBody>
        </Card>
        <ExpansionCard />
      </div>

      <div className="mt-6">
        <HdfsCard />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <ReconciliationCard />
        <CourseLoadCard />
      </div>

      <ConfirmDialog
        open={promoting !== null}
        title={promoting ? `Promote the ${FRAGMENT_LABELS[promoting]} standby` : ""}
        confirmLabel="Fence primary and promote"
        loading={promote.isPending}
        message="The primary is set read-only, the standby must catch up with zero lag and identical table digests, then it becomes writable. The API keeps its current routing until it is restarted with the standby endpoint."
        onConfirm={() => promoting && promote.mutate(promoting)}
        onClose={() => setPromoting(null)}
      />
    </>
  );
}
