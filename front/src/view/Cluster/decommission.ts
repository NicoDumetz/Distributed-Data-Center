import type { DataNodeList } from "~/types/api";

// Preview the safety checks. The backend checks a fresh snapshot before every operation.
export function decommissionBlocker(snapshot?: DataNodeList): string | null {
  if (!snapshot) return null;
  const { nodes, replication_factor: required, missing_blocks: missing, under_replicated_blocks: under } = snapshot;
  const active = nodes.filter((node) => node.available && node.state === "In Service").length;
  if (!active) return null;
  if (required != null && active <= required) {
    return `Decommission unavailable. ${active} in service. Replication ×${required} requires ${required} to stay online. Add or recommission a DataNode and wait for ${required + 1} in service.`;
  }
  if (missing == null || under == null) return "Decommission unavailable until the NameNode reports block health.";
  if (missing || under) return `Decommission unavailable. Missing blocks: ${missing}. Under-replicated blocks: ${under}. Both counts must reach zero.`;
  return null;
}
