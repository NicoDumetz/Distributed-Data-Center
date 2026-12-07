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
import { BookOpen, Plus, Route, Search, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Reads as ReadsApi, Users } from "~/api";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { Field } from "~/components/Field";
import { InteractionFlags } from "~/components/Interactions";
import { DbmsBadge, PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { formatNumber } from "~/helpers/Format";
import { FRAGMENTS, courseTimestamp, userFragment } from "~/helpers/Placement";
import type { Read, ReadQuery } from "~/types/api";

import { ReadFormModal } from "./ReadFormModal";

interface Filters {
  uid: string;
  aid: string;
}

const emptyFilters: Filters = { uid: "", aid: "" };

const columns: Column<Read>[] = [
  { key: "id", header: "Read", render: (read) => <span className="font-mono text-xs text-slate-500">{read.id}</span> },
  {
    key: "user",
    header: "User",
    render: (read) => (
      <Link to={`/users/${encodeURIComponent(read.uid)}`} className="font-mono text-sm text-slate-900 hover:text-brand-700">
        uid {read.uid}
      </Link>
    ),
  },
  {
    key: "article",
    header: "Article",
    render: (read) => (
      <Link to={`/articles/${encodeURIComponent(read.aid)}`} className="font-mono text-sm text-slate-900 hover:text-brand-700">
        aid {read.aid}
      </Link>
    ),
  },
  { key: "when", header: "Read at", render: (read) => <span className="text-slate-600">{courseTimestamp(read.timestamp)}</span> },
  { key: "length", header: "Time", className: "tabular-nums", render: (read) => (read.readTimeLength === null || read.readTimeLength === undefined ? "—" : `${read.readTimeLength} s`) },
  { key: "flags", header: "Interactions", render: (read) => <InteractionFlags read={read} /> },
  { key: "comment", header: "Comment", render: (read) => <span className="text-slate-600">{read.commentDetail || "—"}</span> },
];

export default function Reads() {
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [offset, setOffset] = useState(0);
  const [recording, setRecording] = useState(false);
  const query: ReadQuery = { uid: filters.uid.trim() || undefined, aid: filters.aid.trim() || undefined, offset, limit: PAGE_SIZE };
  const reads = useQuery({ queryKey: queryKeys.reads(query), queryFn: () => ReadsApi.list(query), placeholderData: keepPreviousData });
  const owner = useQuery({ queryKey: queryKeys.user(query.uid ?? ""), queryFn: () => Users.get(query.uid as string), enabled: Boolean(query.uid), retry: false });
  const hasFilters = filters.uid !== "" || filters.aid !== "";
  const routed = owner.data ? userFragment(owner.data.region) : null;

  const reset = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setOffset(0);
  };

  return (
    <>
      <PageHeader
        title="Reads"
        description="Each Read is stored with its user: reads of Beijing users on DBMS1, reads of Hong Kong users on DBMS2. They are never replicated, so a global listing always fans out."
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setRecording(true)}>
            Record read
          </Button>
        }
      />

      <Card>
        <form
          className="grid gap-3 border-b border-slate-100 p-4 sm:grid-cols-[1fr_1fr_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            setFilters(draft);
            setOffset(0);
          }}
        >
          <Field label="User uid">
            <input className="input" placeholder="42" value={draft.uid} onChange={(event) => setDraft({ ...draft, uid: event.target.value })} />
          </Field>
          <Field label="Article aid">
            <input className="input" placeholder="7" value={draft.aid} onChange={(event) => setDraft({ ...draft, aid: event.target.value })} />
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
          {routed ? (
            <>
              User {owner.data?.uid} is in {owner.data?.region}, only
              <DbmsBadge fragment={routed} />
              <span className="text-slate-400">is queried.</span>
            </>
          ) : (
            <>
              Fan-out query on
              <PlacementBadges fragments={FRAGMENTS} />
              <span className="text-slate-400">merged by timestamp, newest first.</span>
            </>
          )}
          {reads.data ? <span className="ml-auto tabular-nums text-slate-500">{formatNumber(reads.data.total)} reads</span> : null}
        </div>

        {reads.isPending ? (
          <LoadingState />
        ) : reads.isError ? (
          <ErrorState error={reads.error} onRetry={() => void reads.refetch()} />
        ) : (
          <>
            <Table columns={columns} rows={reads.data.items} rowKey={(read) => read.id} empty={<EmptyState icon={<BookOpen className="h-5 w-5" />} title={hasFilters ? "No matching read" : "No read yet"} />} />
            <Pagination offset={offset} limit={PAGE_SIZE} total={reads.data.total} onChange={setOffset} />
          </>
        )}
      </Card>

      <ReadFormModal open={recording} onClose={() => setRecording(false)} />
    </>
  );
}
