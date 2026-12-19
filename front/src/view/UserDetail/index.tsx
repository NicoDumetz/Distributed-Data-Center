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
import { ArrowLeft, BookOpen, Minus, Pencil, Plus } from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Users as UsersApi } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { InteractionFlags } from "~/components/Interactions";
import { DbmsBadge, PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { formatNumber } from "~/helpers/Format";
import { FRAGMENT_LABELS, REGION_LABELS, articleFragments, courseTimestamp, userFragment } from "~/helpers/Placement";
import type { JoinedRead } from "~/types/api";
import { ReadFormModal } from "~/view/Reads/ReadFormModal";
import { UserFormModal } from "~/view/Users/UserFormModal";

const columns: Column<JoinedRead>[] = [
  {
    key: "article",
    header: "Article",
    render: (read) => (
      <div>
        <Link to={`/articles/${encodeURIComponent(read.aid)}`} className="font-medium text-slate-900 hover:text-brand-700" onClick={(event) => event.stopPropagation()}>
          {read.article_title}
        </Link>
        <p className="font-mono text-xs text-slate-500">aid {read.aid}</p>
      </div>
    ),
  },
  { key: "category", header: "Category", render: (read) => <Badge tone={read.article_category === "science" ? "violet" : "teal"}>{read.article_category}</Badge> },
  { key: "article-dbms", header: "Article on", render: (read) => <PlacementBadges fragments={articleFragments(read.article_category)} /> },
  { key: "when", header: "Read at", render: (read) => <span className="text-slate-600">{courseTimestamp(read.timestamp)}</span> },
  { key: "length", header: "Time", className: "tabular-nums", render: (read) => (read.readTimeLength === null || read.readTimeLength === undefined ? "—" : `${read.readTimeLength} s`) },
  { key: "flags", header: "Interactions", render: (read) => <InteractionFlags read={read} /> },
  { key: "comment", header: "Comment", render: (read) => <span className="text-slate-600">{read.commentDetail || "—"}</span> },
];

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value ?? "—"}</dd>
    </div>
  );
}

export default function UserDetail() {
  const { uid = "" } = useParams();
  const navigate = useNavigate();
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(false);
  const [recording, setRecording] = useState(false);
  const user = useQuery({ queryKey: queryKeys.user(uid), queryFn: () => UsersApi.get(uid) });
  const page = { offset, limit: PAGE_SIZE };
  const reads = useQuery({ queryKey: queryKeys.userReads(uid, page), queryFn: () => UsersApi.reads(uid, page), placeholderData: keepPreviousData, enabled: user.isSuccess });

  if (user.isPending) {
    return <LoadingState />;
  }
  if (user.isError) {
    return <ErrorState error={user.error} onRetry={() => void user.refetch()} />;
  }

  const profile = user.data;
  const fragment = userFragment(profile.region);

  return (
    <>
      <PageHeader
        eyebrow={
          <button type="button" onClick={() => navigate("/users")} className="inline-flex items-center gap-1 hover:text-slate-900">
            <ArrowLeft className="h-3.5 w-3.5" /> Users
          </button>
        }
        title={profile.name}
        description={`uid ${profile.uid} · ${REGION_LABELS[profile.region]}`}
        actions={
          <>
            <Button variant="secondary" icon={<Pencil className="h-4 w-4" />} onClick={() => setEditing(true)}>
              Edit
            </Button>
            <Button icon={<Plus className="h-4 w-4" />} onClick={() => setRecording(true)}>
              Record read
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader title="Profile" />
          <CardBody>
            <dl className="grid gap-4 sm:grid-cols-3">
              <Detail label="Gender" value={profile.gender} />
              <Detail label="Language" value={profile.language} />
              <Detail label="Department" value={profile.dept} />
              <Detail label="Grade" value={profile.grade} />
              <Detail label="Role" value={profile.role} />
              <Detail label="Preferred tags" value={profile.preferTags} />
              <Detail label="Email" value={profile.email} />
              <Detail label="Phone" value={profile.phone} />
              <Detail label="Obtained credits" value={formatNumber(profile.obtainedCredits ?? null)} />
              <Detail label="Source id" value={<span className="font-mono text-xs">{profile.id}</span>} />
              <Detail label="Created" value={courseTimestamp(profile.timestamp)} />
            </dl>
          </CardBody>
        </Card>

        <Card className="self-start">
          <CardHeader title="Placement" />
          <CardBody className="space-y-3 text-sm text-slate-600">
            <div className="flex items-center justify-between">
              <span>User row</span>
              <DbmsBadge fragment={fragment} />
            </div>
            <div className="flex items-center justify-between">
              <span>Read history</span>
              <DbmsBadge fragment={fragment} />
            </div>
            <p className="border-t border-slate-100 pt-3 text-xs leading-relaxed text-slate-500">
              Region {REGION_LABELS[profile.region]} maps to {fragment ? FRAGMENT_LABELS[fragment] : "—"}. Reads follow their user and are not replicated. The history below joins them with article titles that may live on either DBMS.
            </p>
          </CardBody>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="Read history" description="Read ⋈ Article, newest first" icon={<BookOpen className="h-4 w-4" />} actions={reads.data ? <span className="text-xs tabular-nums text-slate-500">{formatNumber(reads.data.total)} reads</span> : null} />
        {reads.isPending ? (
          <LoadingState />
        ) : reads.isError ? (
          <ErrorState error={reads.error} onRetry={() => void reads.refetch()} />
        ) : (
          <>
            <Table columns={columns} rows={reads.data.items} rowKey={(read) => read.id} empty={<EmptyState icon={<Minus className="h-5 w-5" />} title="No read yet" description="This user has not read any article." />} />
            <Pagination offset={offset} limit={PAGE_SIZE} total={reads.data.total} onChange={setOffset} />
          </>
        )}
      </Card>

      <UserFormModal open={editing} user={profile} onClose={() => setEditing(false)} />
      <ReadFormModal open={recording} user={{ id: profile.uid, text: profile.name }} onClose={() => setRecording(false)} />
    </>
  );
}
