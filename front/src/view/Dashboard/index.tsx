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
import { BookOpen, HardDrive, Newspaper, Server, Trophy, Users as UsersIcon } from "lucide-react";
import { Link } from "react-router-dom";

import { Articles, Derived, Health, Monitoring, Reads, Users } from "~/api";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { EmptyState, LoadingState } from "~/components/Feedback";
import { DbmsBadge } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Stat } from "~/components/Stat";
import { HealthBadge } from "~/components/Status";
import { MONITORING_REFRESH_INTERVAL } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { formatBytes, formatNumber } from "~/helpers/Format";
import { TABLE_LABELS } from "~/helpers/Placement";
import type { Readiness } from "~/types/api";

const SERVICES: { key: keyof Readiness["checks"]; label: string }[] = [
  { key: "dbms1", label: "DBMS1 · MySQL" },
  { key: "dbms2", label: "DBMS2 · MySQL" },
  { key: "namenode", label: "HDFS NameNode" },
  { key: "webhdfs", label: "WebHDFS gateway" },
  { key: "datanodes", label: "HDFS DataNodes" },
];

function Totals() {
  const { isAdmin } = useAuth();
  const totals = useQuery({
    queryKey: ["dashboard", "totals"],
    queryFn: async () => {
      const [users, articles, reads] = await Promise.all([Users.list({ limit: 1 }), Articles.list({ limit: 1 }), Reads.list({ limit: 1 })]);
      return { users: users.total, articles: articles.total, reads: reads.total };
    },
  });
  const hdfs = useQuery({ queryKey: queryKeys.hdfs, queryFn: Monitoring.hdfs, enabled: isAdmin });
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Stat label="Users" value={formatNumber(totals.data?.users)} hint="Beijing + Hong Kong" icon={<UsersIcon className="h-4 w-4" />} />
      <Stat label="Articles" value={formatNumber(totals.data?.articles)} hint="science + technology" icon={<Newspaper className="h-4 w-4" />} />
      <Stat label="Reads" value={formatNumber(totals.data?.reads)} hint="both Read fragments" icon={<BookOpen className="h-4 w-4" />} />
      <Stat label="HDFS used" value={hdfs.data?.metrics ? formatBytes(hdfs.data.metrics.capacity_used_bytes) : "—"} hint={hdfs.data?.metrics ? `${formatNumber(hdfs.data.metrics.total_blocks)} blocks` : "article text, images, videos"} icon={<HardDrive className="h-4 w-4" />} />
    </div>
  );
}

function Fragments() {
  const monitoring = useQuery({ queryKey: queryKeys.databases, queryFn: Monitoring.databases, refetchInterval: MONITORING_REFRESH_INTERVAL * 3 });
  if (monitoring.isPending) {
    return <LoadingState />;
  }
  if (monitoring.isError) {
    return null;
  }
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {monitoring.data.dbms.map((snapshot) => (
        <div key={snapshot.id} className="rounded-lg border border-slate-200 p-4">
          <div className="flex items-center justify-between">
            <DbmsBadge fragment={snapshot.id} />
            <HealthBadge status={snapshot.status} label={snapshot.status === "ok" ? "Online" : "Unavailable"} />
          </div>
          <dl className="mt-3 space-y-1.5 text-sm">
            {snapshot.tables.map((table) => (
              <div key={table.name} className="flex justify-between">
                <dt className="text-slate-600">{TABLE_LABELS[table.name] ?? table.name}</dt>
                <dd className="tabular-nums text-slate-900">≈ {formatNumber(table.rows_estimate)}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </div>
  );
}

function TopToday() {
  const rank = useQuery({ queryKey: queryKeys.popularRank("daily"), queryFn: () => Derived.popularRank("daily"), retry: false });
  if (rank.isPending) {
    return <LoadingState />;
  }
  if (rank.isError) {
    return <EmptyState title="Not computed yet" description="Rebuild Popular-Rank from the Popularity page." />;
  }
  return (
    <ol className="divide-y divide-slate-100">
      {rank.data.articles.map((article, index) => (
        <li key={article.aid} className="flex items-center gap-3 px-5 py-2.5">
          <span className="w-4 text-sm font-semibold tabular-nums text-slate-400">{index + 1}</span>
          <Link to={`/articles/${encodeURIComponent(article.aid)}`} className="min-w-0 flex-1 truncate text-sm font-medium text-slate-900 hover:text-brand-700">
            {article.title}
          </Link>
          <span className="text-xs text-slate-500">{article.category}</span>
        </li>
      ))}
    </ol>
  );
}

export default function Dashboard() {
  const { isAdmin, user } = useAuth();
  const readiness = useQuery({ queryKey: queryKeys.readiness, queryFn: Health.readiness, refetchInterval: 10000 });

  return (
    <>
      <PageHeader title={`Hello ${user?.username ?? ""}`} description="Users and reads are split by region, articles by category, the top 5 by period. Content files live in HDFS." />
      <Totals />

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader title="Fragments" description="Rows per table on each DBMS (information_schema estimate)" icon={<Server className="h-4 w-4" />} actions={<Link to="/distribution" className="text-xs font-medium text-brand-700 hover:text-brand-800">Placement rules</Link>} />
          <CardBody>{isAdmin ? <Fragments /> : <p className="text-sm text-slate-500">Per-DBMS details are visible to administrators.</p>}</CardBody>
        </Card>

        <Card>
          <CardHeader title="Services" icon={<HardDrive className="h-4 w-4" />} />
          <CardBody className="divide-y divide-slate-100 py-1">
            {SERVICES.map((service) => {
              const check = readiness.data?.checks[service.key];
              return (
                <div key={service.key} className="flex items-center justify-between py-2.5 text-sm">
                  <span className="text-slate-700">{service.label}</span>
                  <span className="flex items-center gap-2">
                    {service.key === "datanodes" && check ? (
                      <span className="text-xs tabular-nums text-slate-500">
                        {check.live ?? "—"} / {check.expected ?? "—"}
                      </span>
                    ) : null}
                    <HealthBadge status={check?.status ?? (readiness.isError ? "unavailable" : "unknown")} label={check ? (check.status === "ok" ? "Healthy" : "Down") : "…"} />
                  </span>
                </div>
              );
            })}
          </CardBody>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="Top 5 today" description="Popular-Rank · daily, stored on DBMS1" icon={<Trophy className="h-4 w-4" />} actions={<Link to="/popularity" className="text-xs font-medium text-brand-700 hover:text-brand-800">Weekly and monthly</Link>} />
        <TopToday />
      </Card>
    </>
  );
}
