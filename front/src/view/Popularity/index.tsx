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

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart3, RefreshCw, Search, Trophy, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Derived } from "~/api";
import { Badge } from "~/components/Badge";
import { CatalogSearch, type Lookup } from "~/components/CatalogSearch";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { ContentSummary } from "~/components/ContentSummary";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { DbmsBadge } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { GRANULARITIES, PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { useToast } from "~/contexts/Toast";
import { errorMessage, errorStatus } from "~/helpers/Errors";
import { formatNumber } from "~/helpers/Format";
import { courseTimestamp, rankFragment } from "~/helpers/Placement";
import { useArticleBlob, useObjectUrl } from "~/hooks/useArticleContent";
import type { Article, BeRead, Granularity } from "~/types/api";

const WINDOWS: Record<Granularity, string> = {
  daily: "reads since midnight of the latest read day",
  weekly: "reads of the last 7 days",
  monthly: "reads of the last 30 days",
};

function Thumbnail({ article }: { article: Article }) {
  const first = article.image?.[0] ?? null;
  const blob = useArticleBlob(article.aid, first);
  const url = useObjectUrl(blob.data);
  return <div className="h-16 w-24 shrink-0 overflow-hidden rounded-md border border-slate-200 bg-slate-100">{url ? <img src={url} alt="" className="h-full w-full object-cover" /> : null}</div>;
}

function RankList({ granularity }: { granularity: Granularity }) {
  const rank = useQuery({ queryKey: queryKeys.popularRank(granularity), queryFn: () => Derived.popularRank(granularity), retry: false });

  if (rank.isPending) {
    return <LoadingState />;
  }
  if (rank.isError) {
    return errorStatus(rank.error) === 404 ? (
      <EmptyState icon={<Trophy className="h-5 w-5" />} title="Not computed yet" description="Rebuild Popular-Rank to compute the daily, weekly and monthly top 5." />
    ) : (
      <ErrorState error={rank.error} onRetry={() => void rank.refetch()} />
    );
  }

  const { articles, rank: row } = rank.data;
  return (
    <>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 bg-slate-50/60 px-5 py-2.5 text-xs text-slate-600">
        Read from
        <DbmsBadge fragment={rankFragment(granularity)} />
        <span className="text-slate-400">score = reads + agrees + comments + shares, {WINDOWS[granularity]}.</span>
        <span className="ml-auto text-slate-500">Computed {courseTimestamp(row.timestamp)}</span>
      </div>
      {articles.length === 0 ? (
        <EmptyState title="No read in this window" />
      ) : (
        <ol className="divide-y divide-slate-100">
          {articles.map((article, index) => (
            <li key={article.aid} className="flex items-center gap-4 px-5 py-3">
              <span className="w-6 text-center text-lg font-semibold tabular-nums text-slate-400">{index + 1}</span>
              <Thumbnail article={article} />
              <div className="min-w-0 flex-1">
                <Link to={`/articles/${encodeURIComponent(article.aid)}`} className="font-medium text-slate-900 hover:text-brand-700">
                  {article.title}
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <span className="font-mono">aid {article.aid}</span>
                  <Badge tone={article.category === "science" ? "violet" : "teal"}>{article.category}</Badge>
                  <ContentSummary article={article} />
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

const beReadColumns: Column<BeRead>[] = [
  {
    key: "article",
    header: "Article",
    render: (row) => (
      <Link to={`/articles/${encodeURIComponent(row.aid)}`} className="font-mono text-sm text-slate-900 hover:text-brand-700">
        aid {row.aid}
      </Link>
    ),
  },
  { key: "reads", header: "Reads", className: "text-right tabular-nums", headerClassName: "text-right", render: (row) => formatNumber(row.readNum) },
  { key: "readers", header: "Distinct readers", className: "text-right tabular-nums", headerClassName: "text-right", render: (row) => formatNumber(row.readUidList.length) },
  { key: "agrees", header: "Agrees", className: "text-right tabular-nums", headerClassName: "text-right", render: (row) => formatNumber(row.agreeNum) },
  { key: "comments", header: "Comments", className: "text-right tabular-nums", headerClassName: "text-right", render: (row) => formatNumber(row.commentNum) },
  { key: "shares", header: "Shares", className: "text-right tabular-nums", headerClassName: "text-right", render: (row) => formatNumber(row.shareNum) },
  { key: "computed", header: "Computed", render: (row) => <span className="text-slate-500">{courseTimestamp(row.timestamp)}</span> },
];

export default function Popularity() {
  const { isAdmin } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [granularity, setGranularity] = useState<Granularity>("daily");
  const [offset, setOffset] = useState(0);
  const [article, setArticle] = useState<Lookup>({ text: "" });
  const [aid, setAid] = useState("");
  const query = { aid: aid || undefined, offset, limit: PAGE_SIZE };
  const beRead = useQuery({ queryKey: queryKeys.beRead(query), queryFn: () => Derived.beRead(query), placeholderData: keepPreviousData, retry: false });

  const rebuildBeRead = useMutation({
    mutationFn: Derived.rebuildBeRead,
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["derived", "be-read"] });
      toast.success("Be-Read rebuilt", `${formatNumber(result.articles)} articles aggregated, ${formatNumber(result.science_copies_written)} science copies written to the second DBMS.`);
    },
    onError: (error) => toast.error("Be-Read rebuild failed", errorMessage(error)),
  });

  const rebuildRank = useMutation({
    mutationFn: Derived.rebuildPopularRank,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["derived", "popular-rank"] });
      toast.success("Popular-Rank rebuilt", "Daily stored on DBMS1, weekly and monthly on DBMS2.");
    },
    onError: (error) => toast.error("Popular-Rank rebuild failed", errorMessage(error)),
  });

  return (
    <>
      <PageHeader
        title="Popularity"
        description="Be-Read aggregates every Read per article and follows the article placement. Popular-Rank keeps the top 5 articles per period: daily on DBMS1, weekly and monthly on DBMS2."
        actions={
          isAdmin ? (
            <>
              <Button variant="secondary" icon={<RefreshCw className="h-4 w-4" />} loading={rebuildBeRead.isPending} onClick={() => rebuildBeRead.mutate()}>
                Rebuild Be-Read
              </Button>
              <Button icon={<RefreshCw className="h-4 w-4" />} loading={rebuildRank.isPending} onClick={() => rebuildRank.mutate()}>
                Rebuild Popular-Rank
              </Button>
            </>
          ) : null
        }
      />

      <Card>
        <CardHeader
          title="Top 5 articles"
          icon={<Trophy className="h-4 w-4" />}
          actions={
            <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1 text-xs font-medium">
              {GRANULARITIES.map((item) => (
                <button key={item} type="button" onClick={() => setGranularity(item)} className={item === granularity ? "rounded-md bg-white px-3 py-1.5 text-slate-900 shadow-sm" : "rounded-md px-3 py-1.5 text-slate-500 hover:text-slate-900"}>
                  {item}
                </button>
              ))}
            </div>
          }
        />
        <RankList granularity={granularity} />
      </Card>

      <Card className="mt-6">
        <CardHeader title="Be-Read" description="One row per article: science rows exist on both DBMS, technology rows on DBMS2" icon={<BarChart3 className="h-4 w-4" />} actions={beRead.data ? <span className="text-xs tabular-nums text-slate-500">{formatNumber(beRead.data.total)} rows across fragments</span> : null} />
        <CardBody className="border-b border-slate-100 py-3">
          <form
            className="flex max-w-lg items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              setAid(article.id ?? "");
              setOffset(0);
            }}
          >
            <CatalogSearch kind="article" value={article} onChange={setArticle} />
            <Button type="submit" variant="secondary" icon={<Search className="h-4 w-4" />}>
              Search
            </Button>
            {aid ? (
              <Button
                variant="ghost"
                icon={<X className="h-4 w-4" />}
                aria-label="Clear filter"
                onClick={() => {
                  setAid("");
                  setArticle({ text: "" });
                  setOffset(0);
                }}
              />
            ) : null}
          </form>
        </CardBody>
        {beRead.isPending ? (
          <LoadingState />
        ) : beRead.isError ? (
          errorStatus(beRead.error) === 404 ? (
            <EmptyState title="Not computed for this article" description="Rebuild Be-Read after loading reads." />
          ) : (
            <ErrorState error={beRead.error} onRetry={() => void beRead.refetch()} />
          )
        ) : (
          <>
            <Table columns={beReadColumns} rows={beRead.data.items} rowKey={(row) => row.aid} empty={<EmptyState title="Be-Read is empty" description="Rebuild Be-Read to aggregate the reads." />} />
            <Pagination offset={offset} limit={PAGE_SIZE} total={beRead.data.total} onChange={setOffset} />
          </>
        )}
      </Card>
    </>
  );
}
