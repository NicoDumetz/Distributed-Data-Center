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
import { Plus, Route, Search, Users as UsersIcon, X } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Users as UsersApi } from "~/api";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { Field } from "~/components/Field";
import { DbmsBadge, PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { PAGE_SIZE, REGIONS } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { formatNumber } from "~/helpers/Format";
import { FRAGMENTS, REGION_LABELS, userFragment } from "~/helpers/Placement";
import type { CourseUser, CourseUserQuery, Region } from "~/types/api";

import { UserFormModal } from "./UserFormModal";

interface Filters {
  region: Region | "";
  name: string;
}

const emptyFilters: Filters = { region: "", name: "" };

const columns: Column<CourseUser>[] = [
  {
    key: "user",
    header: "User",
    render: (user) => (
      <div>
        <p className="font-medium text-slate-900">{user.name}</p>
        <p className="font-mono text-xs text-slate-500">uid {user.uid}</p>
      </div>
    ),
  },
  { key: "region", header: "Region", render: (user) => REGION_LABELS[user.region] },
  { key: "dbms", header: "Stored on", render: (user) => <DbmsBadge fragment={userFragment(user.region)} /> },
  { key: "dept", header: "Department", render: (user) => user.dept ?? "—" },
  { key: "grade", header: "Grade", render: (user) => user.grade ?? "—" },
  { key: "language", header: "Language", render: (user) => user.language ?? "—" },
  { key: "tags", header: "Preferred tags", render: (user) => user.preferTags ?? "—" },
  { key: "credits", header: "Credits", className: "text-right tabular-nums", headerClassName: "text-right", render: (user) => formatNumber(user.obtainedCredits ?? null) },
];

export default function Users() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState<Filters>(emptyFilters);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const query: CourseUserQuery = { region: filters.region || undefined, name: filters.name.trim() || undefined, offset, limit: PAGE_SIZE };
  const users = useQuery({ queryKey: queryKeys.users(query), queryFn: () => UsersApi.list(query), placeholderData: keepPreviousData });
  const hasFilters = filters.region !== "" || filters.name !== "";
  const routed = filters.region ? userFragment(filters.region) : null;

  const reset = () => {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setOffset(0);
  };

  return (
    <>
      <PageHeader
        title="Users"
        description="Users are fragmented by region: Beijing users live on DBMS1, Hong Kong users on DBMS2. Without a region filter the API queries both and merges the results."
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setCreating(true)}>
            New user
          </Button>
        }
      />

      <Card>
        <form
          className="grid gap-3 border-b border-slate-100 p-4 sm:grid-cols-[12rem_1fr_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            setFilters(draft);
            setOffset(0);
          }}
        >
          <Field label="Region">
            <select className="input" value={draft.region} onChange={(event) => setDraft({ ...draft, region: event.target.value as Region | "" })}>
              <option value="">All regions</option>
              {REGIONS.map((region) => (
                <option key={region} value={region}>
                  {REGION_LABELS[region]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Name">
            <input className="input" placeholder="user42" value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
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
              Routed to a single fragment:
              <DbmsBadge fragment={routed} />
              <span className="text-slate-400">the other DBMS was not queried.</span>
            </>
          ) : (
            <>
              Fan-out query on
              <PlacementBadges fragments={FRAGMENTS} />
              <span className="text-slate-400">results merged and sorted by uid.</span>
            </>
          )}
          {users.data ? <span className="ml-auto tabular-nums text-slate-500">{formatNumber(users.data.total)} users</span> : null}
        </div>

        {users.isPending ? (
          <LoadingState />
        ) : users.isError ? (
          <ErrorState error={users.error} onRetry={() => void users.refetch()} />
        ) : (
          <>
            <Table
              columns={columns}
              rows={users.data.items}
              rowKey={(user) => user.uid}
              onRowClick={(user) => navigate(`/users/${encodeURIComponent(user.uid)}`)}
              empty={<EmptyState icon={<UsersIcon className="h-5 w-5" />} title={hasFilters ? "No matching user" : "No user yet"} description={hasFilters ? "Adjust the filters and try again." : "Load the course dataset with the bulk loader or create a user."} />}
            />
            <Pagination offset={offset} limit={PAGE_SIZE} total={users.data.total} onChange={setOffset} />
          </>
        )}
      </Card>

      <UserFormModal open={creating} onClose={() => setCreating(false)} onSaved={(user) => navigate(`/users/${encodeURIComponent(user.uid)}`)} />
    </>
  );
}
