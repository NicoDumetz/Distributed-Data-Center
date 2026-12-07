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

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Map as MapIcon, ShieldCheck, Split, XCircle } from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";

import { Articles, Monitoring, Users } from "~/api";
import { Badge } from "~/components/Badge";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { Callout, ErrorState, LoadingState } from "~/components/Feedback";
import { DbmsBadge, PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { CATEGORIES, GRANULARITIES, MONITORING_REFRESH_INTERVAL, REGIONS } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { cn } from "~/helpers/Cn";
import { formatBytes, formatNumber } from "~/helpers/Format";
import { FRAGMENTS, FRAGMENT_LABELS, PLACEMENT_RULES, REGION_LABELS, TABLE_LABELS, articleFragments, rankFragment, userFragment } from "~/helpers/Placement";
import type { DbmsSnapshot, Fragment } from "~/types/api";

type SimTable = "user" | "article" | "read" | "be-read" | "rank";

const SIM_OPTIONS: Record<SimTable, { label: string; keyLabel: string; values: readonly string[] }> = {
  user: { label: "User", keyLabel: "Region", values: REGIONS },
  read: { label: "Read", keyLabel: "Region of the reader", values: REGIONS },
  article: { label: "Article", keyLabel: "Category", values: CATEGORIES },
  "be-read": { label: "Be-Read", keyLabel: "Category of the article", values: CATEGORIES },
  rank: { label: "Popular-Rank", keyLabel: "Granularity", values: GRANULARITIES },
};

function simulate(table: SimTable, value: string): Fragment[] {
  switch (table) {
    case "user":
    case "read": {
      const fragment = userFragment(value);
      return fragment ? [fragment] : [];
    }
    case "article":
    case "be-read":
      return articleFragments(value);
    case "rank":
      return [rankFragment(value as (typeof GRANULARITIES)[number])];
  }
}

function Simulator() {
  const [table, setTable] = useState<SimTable>("article");
  const [value, setValue] = useState<string>("science");
  const option = SIM_OPTIONS[table];
  const fragments = simulate(table, value);

  return (
    <Card>
      <CardHeader title="Where would it go?" description="The same placement functions the backend applies on every write" icon={<Split className="h-4 w-4" />} />
      <CardBody className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 text-xs text-slate-500">
            <span>Table</span>
            <select
              className="input"
              value={table}
              onChange={(event) => {
                const next = event.target.value as SimTable;
                setTable(next);
                setValue(SIM_OPTIONS[next].values[0]);
              }}
            >
              {(Object.keys(SIM_OPTIONS) as SimTable[]).map((key) => (
                <option key={key} value={key}>
                  {SIM_OPTIONS[key].label}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs text-slate-500">
            <span>{option.keyLabel}</span>
            <select className="input" value={value} onChange={(event) => setValue(event.target.value)}>
              {option.values.map((item) => (
                <option key={item} value={item}>
                  {REGION_LABELS[item as keyof typeof REGION_LABELS] ?? item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="grid grid-cols-2 gap-3">
          {FRAGMENTS.map((fragment) => {
            const hit = fragments.includes(fragment);
            return (
              <div key={fragment} className={cn("rounded-lg border px-4 py-3 transition", hit ? (fragment === "dbms1" ? "border-dbms1-200 bg-dbms1-50" : "border-dbms2-200 bg-dbms2-50") : "border-slate-200 bg-white opacity-60")}>
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-900">{FRAGMENT_LABELS[fragment]}</span>
                  {hit ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <XCircle className="h-4 w-4 text-slate-300" />}
                </div>
                <p className="mt-1 text-xs text-slate-600">{hit ? (fragments.length > 1 ? "Receives a replica" : "Receives the row") : "Not written"}</p>
              </div>
            );
          })}
        </div>
      </CardBody>
    </Card>
  );
}

function ExactCounts() {
  const counts = useQuery({
    queryKey: ["distribution", "exact"],
    queryFn: async () => {
      const [beijing, hongkong, science, technology] = await Promise.all([
        Users.list({ region: "Beijing", limit: 1 }),
        Users.list({ region: "HongKong", limit: 1 }),
        Articles.list({ category: "science", limit: 1 }),
        Articles.list({ category: "technology", limit: 1 }),
      ]);
      return { beijing: beijing.total, hongkong: hongkong.total, science: science.total, technology: technology.total };
    },
  });

  const row = (label: ReactNode, value: number | undefined, fragments: Fragment[]) => (
    <div className="flex items-center justify-between gap-3 py-2">
      <span className="text-sm text-slate-700">{label}</span>
      <span className="flex items-center gap-3">
        <span className="text-sm font-semibold tabular-nums text-slate-900">{value === undefined ? "—" : formatNumber(value)}</span>
        <PlacementBadges fragments={fragments} className="w-[10.5rem] flex-nowrap justify-end" />
      </span>
    </div>
  );

  return (
    <Card>
      <CardHeader title="Exact counts" description="COUNT(*) through the API, per placement key" />
      <CardBody className="divide-y divide-slate-100 py-2">
        {counts.isError ? <ErrorState error={counts.error} /> : null}
        {row("Users · Beijing", counts.data?.beijing, ["dbms1"])}
        {row("Users · Hong Kong", counts.data?.hongkong, ["dbms2"])}
        {row("Articles · science", counts.data?.science, ["dbms1", "dbms2"])}
        {row("Articles · technology", counts.data?.technology, ["dbms2"])}
      </CardBody>
    </Card>
  );
}

function FragmentTables({ snapshot }: { snapshot: DbmsSnapshot }) {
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
        actions={snapshot.status === "ok" ? <Badge tone="green" dot>Online</Badge> : <Badge tone="red" dot>Unavailable</Badge>}
      />
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-100 text-left text-xs text-slate-500">
            <th className="px-5 py-2 font-medium">Table</th>
            <th className="px-5 py-2 text-right font-medium">Rows ≈</th>
            <th className="px-5 py-2 text-right font-medium">Data</th>
            <th className="px-5 py-2 text-right font-medium">Index</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {snapshot.tables.map((table) => (
            <tr key={table.name}>
              <td className="px-5 py-2 text-slate-900">{TABLE_LABELS[table.name] ?? table.name}</td>
              <td className="px-5 py-2 text-right tabular-nums">{formatNumber(table.rows_estimate)}</td>
              <td className="px-5 py-2 text-right tabular-nums text-slate-600">{formatBytes(table.data_bytes)}</td>
              <td className="px-5 py-2 text-right tabular-nums text-slate-600">{formatBytes(table.index_bytes)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function ReplicaCheck() {
  const monitoring = useQuery({ queryKey: queryKeys.databases, queryFn: Monitoring.databases, refetchInterval: MONITORING_REFRESH_INTERVAL * 3 });
  if (monitoring.isPending) {
    return <LoadingState />;
  }
  if (monitoring.isError) {
    return <ErrorState error={monitoring.error} onRetry={() => void monitoring.refetch()} />;
  }
  const replica = monitoring.data.science_article_replica;
  return (
    <>
      <div className="grid gap-6 lg:grid-cols-2">
        {monitoring.data.dbms.map((snapshot) => (
          <FragmentTables key={snapshot.id} snapshot={snapshot} />
        ))}
      </div>
      <Card className="mt-6">
        <CardHeader title="Science replica consistency" description="SHA-256 over the ordered science article metadata on each DBMS" icon={<ShieldCheck className="h-4 w-4" />} actions={replica.consistent === true ? <Badge tone="green" dot>Identical</Badge> : replica.consistent === false ? <Badge tone="red" dot>Diverged</Badge> : <Badge tone="slate">Unavailable</Badge>} />
        <CardBody className="grid gap-4 sm:grid-cols-2">
          {(["dbms1", "dbms2"] as Fragment[]).map((fragment) => {
            const digest = replica[fragment];
            return (
              <div key={fragment} className="space-y-1">
                <div className="flex items-center justify-between">
                  <DbmsBadge fragment={fragment} />
                  <span className="text-sm tabular-nums text-slate-700">{digest ? `${formatNumber(digest.rows)} rows` : "—"}</span>
                </div>
                <p className="break-all font-mono text-[11px] text-slate-500">{digest?.sha256 ?? "—"}</p>
              </div>
            );
          })}
        </CardBody>
      </Card>
    </>
  );
}

export default function Distribution() {
  const { isAdmin } = useAuth();
  return (
    <>
      <PageHeader title="Data distribution" description="How the five course tables are fragmented and replicated between DBMS1 and DBMS2, with the live content of each fragment." />

      <Card>
        <CardHeader title="Placement rules" icon={<MapIcon className="h-4 w-4" />} />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-left text-xs text-slate-500">
                <th className="px-5 py-2 font-medium">Table</th>
                <th className="px-5 py-2 font-medium">Fragmented by</th>
                <th className="px-5 py-2 font-medium">
                  <DbmsBadge fragment="dbms1" />
                </th>
                <th className="px-5 py-2 font-medium">
                  <DbmsBadge fragment="dbms2" />
                </th>
                <th className="px-5 py-2 font-medium">Replication</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {PLACEMENT_RULES.map((rule) => (
                <tr key={rule.table}>
                  <td className="px-5 py-2.5 font-medium text-slate-900">{rule.table}</td>
                  <td className="px-5 py-2.5 text-slate-600">{rule.key}</td>
                  <td className="px-5 py-2.5 text-slate-700">{rule.dbms1}</td>
                  <td className="px-5 py-2.5 text-slate-700">{rule.dbms2}</td>
                  <td className="px-5 py-2.5 text-slate-600">{rule.replicated}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Simulator />
        <ExactCounts />
      </div>

      <div className="mt-6">{isAdmin ? <ReplicaCheck /> : <Callout>Per-DBMS table sizes and the replica checksum are visible to administrators.</Callout>}</div>
    </>
  );
}
