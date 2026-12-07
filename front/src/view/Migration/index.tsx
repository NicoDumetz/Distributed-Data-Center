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
import { ArrowRight, Building2, CheckCircle2, Play } from "lucide-react";

import { Migration as MigrationApi } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { Callout, EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { Meter } from "~/components/Meter";
import { DbmsBadge } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { OPERATION_POLL_INTERVAL } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { formatBytes, formatDateTime, formatNumber, ratio } from "~/helpers/Format";
import { TABLE_LABELS } from "~/helpers/Placement";
import type { Migration as MigrationState } from "~/types/api";

const statusTones = { queued: "slate", running: "blue", completed: "green", failed: "red" } as const;

function DataCenter({ name, detail }: { name: string; detail: string }) {
  return (
    <div className="flex-1 rounded-lg border border-slate-200 p-4">
      <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
        <Building2 className="h-4 w-4 text-slate-400" /> {name}
      </p>
      <p className="mt-1 text-xs text-slate-500">{detail}</p>
      <div className="mt-3 flex gap-1.5">
        <DbmsBadge fragment="dbms1" />
        <DbmsBadge fragment="dbms2" />
        <Badge tone="amber">HDFS</Badge>
      </div>
    </div>
  );
}

function Progress({ state }: { state: MigrationState }) {
  const total = state.files.total ?? null;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone={statusTones[state.status]} dot>
          {state.status}
        </Badge>
        <span className="text-sm text-slate-700">{state.stage}</span>
        <span className="ml-auto text-xs text-slate-500">Started {formatDateTime(state.started_at)}</span>
      </div>
      {state.status === "running" && state.current_table ? (
        <p className="text-xs text-slate-500">
          Copying {TABLE_LABELS[state.current_table] ?? state.current_table}: {formatNumber(state.rows_copied ?? 0)} rows
        </p>
      ) : null}
      <Meter progress value={total ? ratio(state.files.verified, total) : null} label="HDFS files copied and SHA-256 verified" detail={`${formatNumber(state.files.verified)}${total ? ` of ${formatNumber(total)}` : ""} · ${formatBytes(state.files.bytes)}`} />
      {state.tables.length > 0 ? (
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs text-slate-500">
              <th className="py-2 font-medium">Table</th>
              <th className="py-2 font-medium">Route</th>
              <th className="py-2 pr-6 text-right font-medium">Rows</th>
              <th className="py-2 font-medium">SHA-256</th>
              <th className="py-2 font-medium" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {state.tables.map((table, index) => (
              <tr key={`${table.table}-${table.source}-${table.destination}-${index}`}>
                <td className="py-2 text-slate-900">{TABLE_LABELS[table.table] ?? table.table}</td>
                <td className="py-2">
                  <span className="inline-flex items-center gap-1.5">
                    <DbmsBadge fragment={table.source} />
                    <ArrowRight className="h-3 w-3 text-slate-400" />
                    <span className="text-xs text-slate-500">DC2</span>
                    <DbmsBadge fragment={table.destination} />
                  </span>
                </td>
                <td className="py-2 pr-6 text-right tabular-nums">{formatNumber(table.rows)}</td>
                <td className="py-2 font-mono text-[11px] text-slate-500">{table.sha256.slice(0, 16)}…</td>
                <td className="py-2 text-right">
                  <CheckCircle2 className="ml-auto h-4 w-4 text-emerald-600" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      {state.status === "completed" ? <Callout>Every table and file was copied and verified. The source data center is untouched and the API still routes to it.</Callout> : null}
      {state.status === "failed" ? <Callout tone="danger">Stopped with {state.error_type ?? "an error"}. Start it again to resume: copies are idempotent.</Callout> : null}
    </div>
  );
}

export default function Migration() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const migration = useQuery({
    queryKey: queryKeys.migration,
    queryFn: MigrationApi.current,
    refetchInterval: (query) => (query.state.data && (query.state.data.status === "queued" || query.state.data.status === "running") ? OPERATION_POLL_INTERVAL : false),
  });
  const start = useMutation({
    mutationFn: MigrationApi.start,
    onSuccess: (state) => queryClient.setQueryData(queryKeys.migration, state),
    onError: (error) => toast.error("Migration refused", errorMessage(error)),
  });
  const running = migration.data?.status === "queued" || migration.data?.status === "running";

  return (
    <>
      <PageHeader
        title="Data center migration"
        description="Copies every fragment and every article file from this data center to a second one, verifying row counts and SHA-256 digests. The source is preserved."
        actions={
          <Button icon={<Play className="h-4 w-4" />} loading={start.isPending} disabled={running} onClick={() => start.mutate()}>
            {migration.data?.status === "failed" ? "Resume migration" : "Migrate to DC2"}
          </Button>
        }
      />

      <Card>
        <CardBody className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-center">
          <DataCenter name="DC1 · source" detail="Serves the API" />
          <ArrowRight className="mx-auto h-5 w-5 shrink-0 rotate-90 text-slate-400 sm:rotate-0" />
          <DataCenter name="DC2 · destination" detail="Configured by the DC2_* settings" />
        </CardBody>
      </Card>

      <Card className="mt-6">
        <CardHeader title="Progress" />
        <CardBody>
          {migration.isPending ? (
            <LoadingState />
          ) : migration.isError ? (
            <ErrorState error={migration.error} onRetry={() => void migration.refetch()} />
          ) : migration.data ? (
            <Progress state={migration.data} />
          ) : (
            <EmptyState title="No migration yet" description="The state is kept in memory by the API and resets when it restarts." />
          )}
        </CardBody>
      </Card>
    </>
  );
}
