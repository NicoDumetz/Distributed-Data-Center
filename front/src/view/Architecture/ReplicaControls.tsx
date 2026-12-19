import { useMutation } from "@tanstack/react-query";
import { Database, Loader2, Plus, RefreshCw, Unplug } from "lucide-react";
import { useState } from "react";

import { Monitoring } from "~/api";
import { Button } from "~/components/Button";
import { ConfirmDialog } from "~/components/ConfirmDialog";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { formatNumber } from "~/helpers/Format";
import type { Dbms3Action, Dbms3Status, DbmsExpansion, DbmsRetirement } from "~/types/api";

interface Props {
  status?: Dbms3Status;
  action?: Dbms3Action;
  error: boolean;
  retry: () => void;
}

export const replicaLabels = {
  add: "Adding DBMS3 and verifying the copy",
  replicate: "Copying and verifying Science data",
  check: "Comparing DBMS1 and DBMS3",
  remove: "Verifying and removing DBMS3",
};

function rowSummary(articles: number, aggregates: number) {
  return `${formatNumber(articles)} science article${articles === 1 ? "" : "s"} and ${formatNumber(aggregates)} Be-Read row${aggregates === 1 ? "" : "s"}`;
}

export function ReplicaControls({ status, action, error, retry }: Props) {
  const toast = useToast();
  const [preview, setPreview] = useState<DbmsRetirement | null>(null);
  const mutation = useMutation({
    mutationFn: (kind: Dbms3Action): Promise<DbmsExpansion | DbmsRetirement> => {
      switch (kind) {
        case "add": return Monitoring.expand();
        case "replicate": return Monitoring.replicate();
        default: return Monitoring.retire("DBMS3", kind === "check");
      }
    },
    onSuccess: (result) => {
      if ("counts" in result) {
        toast.success("DBMS3 synchronized", `${rowSummary(result.counts.articles, result.counts.be_read)} verified.`);
      } else if (result.dry_run) {
        setPreview(result);
      } else {
        toast.success("DBMS3 removed", "The MySQL server and its data were kept.");
      }
    },
    onError: (cause) => toast.error("DBMS3 operation failed", errorMessage(cause)),
  });
  const busy = mutation.isPending || !!action;
  const title = action ? replicaLabels[action] : error ? "DBMS3 status unavailable" : !status ? "Checking DBMS3…"
    : !status.active ? "Optional Science replica" : !status.available ? "DBMS3 unavailable"
    : status.sync_failed ? "DBMS3 needs a replication retry" : "DBMS3 · Science replica";

  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-5 py-3">
      {busy || (!status && !error) ? <Loader2 className="h-5 w-5 animate-spin text-sky-600" /> : <Database className="h-5 w-5 text-sky-600" />}
      <div className="mr-auto" role="status">
        <p className="text-sm font-medium text-slate-900">{title}</p>
        <p className="text-xs text-slate-500">DBMS1 → DBMS3 · Science articles and Be-Read aggregates</p>
      </div>
      {error ? <Button size="sm" variant="secondary" onClick={retry}>Retry</Button> : status?.active ? (
        <>
          <Button size="sm" variant="secondary" disabled={busy} icon={<RefreshCw className="h-4 w-4" />} onClick={() => mutation.mutate("replicate")}>Replicate data</Button>
          <Button size="sm" variant="secondary" disabled={busy} icon={<Unplug className="h-4 w-4 text-rose-600" />} onClick={() => mutation.mutate("check")}>Remove DBMS3</Button>
        </>
      ) : (
        <Button size="sm" variant="secondary" disabled={busy || !status} icon={<Plus className="h-4 w-4" />} onClick={() => mutation.mutate("add")}>Add DBMS3</Button>
      )}
      <ConfirmDialog
        open={!!preview && !busy && !!status?.active}
        title="Remove DBMS3?"
        confirmLabel="Remove DBMS3"
        message={`Verified ${rowSummary(preview?.verified_articles ?? 0, preview?.verified_aggregates ?? 0)}. Removing DBMS3 stops replication and keeps its server and data. DBMS1 and DBMS2 stay online.`}
        onClose={() => setPreview(null)}
        onConfirm={() => { setPreview(null); mutation.mutate("remove"); }}
      />
    </div>
  );
}
