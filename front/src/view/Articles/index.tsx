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

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Newspaper, Plus, Route, Search, X } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Articles as ArticlesApi } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { ContentSummary } from "~/components/ContentSummary";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { Field } from "~/components/Field";
import { DbmsBadge, PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { CATEGORIES, PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { formatNumber } from "~/helpers/Format";
import { articleFragments, courseTimestamp } from "~/helpers/Placement";
import type { Article, ArticleQuery, Category } from "~/types/api";

import { ArticleFormModal } from "./ArticleFormModal";

interface Filters {
  category: Category | "";
  title: string;
  language: string;
}

const emptyFilters: Filters = { category: "", title: "", language: "" };

const columns: Column<Article>[] = [
  {
    key: "title",
    header: "Article",
    render: (article) => (
      <div>
        <p className="font-medium text-slate-900">{article.title}</p>
        <p className="font-mono text-xs text-slate-500">aid {article.aid}</p>
      </div>
    ),
  },
  { key: "category", header: "Category", render: (article) => <Badge tone={article.category === "science" ? "violet" : "teal"}>{article.category}</Badge> },
  { key: "dbms", header: "Stored on", render: (article) => <PlacementBadges fragments={articleFragments(article.category)} /> },
  { key: "authors", header: "Authors", render: (article) => article.authors ?? "—" },
  { key: "language", header: "Language", render: (article) => article.language ?? "—" },
  { key: "content", header: "HDFS content", render: (article) => <ContentSummary article={article} /> },
  { key: "timestamp", header: "Published", render: (article) => <span className="text-slate-500">{courseTimestamp(article.timestamp)}</span> },
];

export default function Articles() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const query: ArticleQuery = { category: filters.category || undefined, title: filters.title.trim() || undefined, language: filters.language.trim() || undefined, offset, limit: PAGE_SIZE };
  const articles = useQuery({ queryKey: queryKeys.articles(query), queryFn: () => ArticlesApi.list(query), placeholderData: keepPreviousData });
  const hasFilters = Object.values(filters).some((value) => value !== "");

  const reset = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setOffset(0);
  };

  return (
    <>
      <PageHeader
        title="Articles"
        description="Article metadata is fragmented by category: science is replicated on DBMS1 and DBMS2, technology is stored on DBMS2 only. Text, images and videos are files in HDFS."
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setCreating(true)}>
            New article
          </Button>
        }
      />

      <Card>
        <form
          className="grid gap-3 border-b border-slate-100 p-4 sm:grid-cols-[12rem_1fr_10rem_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            setFilters(draft);
            setOffset(0);
          }}
        >
          <Field label="Category">
            <select className="input" value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value as Category | "" })}>
              <option value="">All categories</option>
              {CATEGORIES.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Title">
            <input className="input" placeholder="title42" value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} />
          </Field>
          <Field label="Language">
            <input className="input" placeholder="en" value={draft.language} onChange={(event) => setDraft({ ...draft, language: event.target.value })} />
          </Field>
          <div className="flex items-end gap-2">
            <Button type="submit" variant="secondary" icon={<Search className="h-4 w-4" />}>
              Search
            </Button>
            {hasFilters ? <Button variant="ghost" icon={<X className="h-4 w-4" />} onClick={reset} aria-label="Clear filters" /> : null}
          </div>
        </form>

        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 bg-slate-50/60 px-4 py-2.5 text-xs text-slate-600">
          <Route className="h-3.5 w-3.5 text-slate-400" />
          {filters.category ? (
            <>
              Read from one replica:
              <DbmsBadge fragment={articleFragments(filters.category)[0]} />
              <span className="text-slate-400">{filters.category === "science" ? "science is also on DBMS2, one copy is enough to answer." : "technology only exists on DBMS2."}</span>
            </>
          ) : (
            <>
              Science read from
              <DbmsBadge fragment="dbms1" />
              technology from
              <DbmsBadge fragment="dbms2" />
              <span className="text-slate-400">each article counted once, merged by aid.</span>
            </>
          )}
          {articles.data ? <span className="ml-auto tabular-nums text-slate-500">{formatNumber(articles.data.total)} articles</span> : null}
        </div>

        {articles.isPending ? (
          <LoadingState />
        ) : articles.isError ? (
          <ErrorState error={articles.error} onRetry={() => void articles.refetch()} />
        ) : (
          <>
            <Table
              columns={columns}
              rows={articles.data.items}
              rowKey={(article) => article.aid}
              onRowClick={(article) => navigate(`/articles/${encodeURIComponent(article.aid)}`)}
              empty={<EmptyState icon={<Newspaper className="h-5 w-5" />} title={hasFilters ? "No matching article" : "No article yet"} description={hasFilters ? "Adjust the filters and try again." : "Load the course dataset with the bulk loader or create an article."} />}
            />
            <Pagination offset={offset} limit={PAGE_SIZE} total={articles.data.total} onChange={setOffset} />
          </>
        )}
      </Card>

      <ArticleFormModal open={creating} onClose={() => setCreating(false)} onSaved={(article) => navigate(`/articles/${encodeURIComponent(article.aid)}`)} />
    </>
  );
}
