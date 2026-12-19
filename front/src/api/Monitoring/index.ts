// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { UPLOAD_TIMEOUT } from "~/constants/app";
import { emitActivity } from "~/helpers/Activity";
import { http } from "~/helpers/Api";
import type { BulkLoadStatus, DatabaseMonitoring, Dbms3Action, Dbms3Status, DbmsExpansion, DbmsRetirement, Fragment, HdfsMonitoring, ReconciliationReport, StandbyPromotion, StandbyStatus } from "~/types/api";

async function trackReplica<T extends DbmsExpansion | DbmsRetirement>(action: Dbms3Action, request: () => Promise<T>): Promise<T> {
  const started = Date.now();
  const label = { add: "Add DBMS3", replicate: "Replicate DBMS1 to DBMS3", check: "Verify DBMS3 before removal", remove: "Remove DBMS3" }[action];
  const base = { kind: "dbms3" as const, action, requestId: `dbms3-${started}-${Math.random()}` };
  emitActivity({ ...base, label, phase: "start", durationMs: 0 });
  try {
    const result = await request();
    const summary = "counts" in result
      ? `Science: ${result.counts.articles} · Be-Read: ${result.counts.be_read} · verified`
      : result.dry_run ? "verified" : "data retained";
    emitActivity({ ...base, label: `${label} · ${summary}`, phase: "done", durationMs: Date.now() - started });
    return result;
  } catch (error) {
    emitActivity({ ...base, label: `${label} failed`, phase: "error", durationMs: Date.now() - started });
    throw error;
  }
}

export class Monitoring {
  static endpoint = "/admin/monitoring";

  static async databases(): Promise<DatabaseMonitoring> {
    const { data } = await http.get<DatabaseMonitoring>(`${Monitoring.endpoint}/databases`, { trackActivity: false });
    return data;
  }

  static async hdfs(): Promise<HdfsMonitoring> {
    const { data } = await http.get<HdfsMonitoring>(`${Monitoring.endpoint}/hdfs`, { trackActivity: false });
    return data;
  }

  static async standby(): Promise<StandbyStatus[]> {
    const { data } = await http.get<StandbyStatus[]>(`${Monitoring.endpoint}/databases/standby`, { trackActivity: false });
    return data;
  }

  static async reconciliation(): Promise<ReconciliationReport> {
    const { data } = await http.get<ReconciliationReport>(`${Monitoring.endpoint}/reconciliation`, { trackActivity: false });
    return data;
  }

  static async deleteOrphan(path: string): Promise<{ state: string; path: string; confirmed: boolean }> {
    const { data } = await http.post(`${Monitoring.endpoint}/reconciliation/orphans/delete`, { path, confirm: true }, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async loadStatus(): Promise<BulkLoadStatus> {
    const { data } = await http.get<BulkLoadStatus>(`${Monitoring.endpoint}/loader`, { trackActivity: false });
    return data;
  }

  static async resumeLoad(): Promise<BulkLoadStatus> {
    const { data } = await http.post<BulkLoadStatus>(`${Monitoring.endpoint}/loader/resume`, undefined, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async promote(fragment: Fragment): Promise<StandbyPromotion> {
    const { data } = await http.post<StandbyPromotion>(`${Monitoring.endpoint}/databases/${fragment}/standby/promote`, { confirm: true }, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async dbms3(): Promise<Dbms3Status> {
    const { data } = await http.get<Dbms3Status>(`${Monitoring.endpoint}/databases/DBMS3`, { trackActivity: false });
    return data;
  }

  static expand(): Promise<DbmsExpansion> {
    return trackReplica("add", async () => {
      const { data } = await http.post<DbmsExpansion>(`${Monitoring.endpoint}/databases/expand`, undefined, { timeout: UPLOAD_TIMEOUT });
      return data;
    });
  }

  static replicate(): Promise<DbmsExpansion> {
    return trackReplica("replicate", async () => {
      const { data } = await http.post<DbmsExpansion>(`${Monitoring.endpoint}/databases/DBMS3/replicate`, undefined, { timeout: UPLOAD_TIMEOUT });
      return data;
    });
  }

  static retire(dbmsId: string, dryRun: boolean): Promise<DbmsRetirement> {
    return trackReplica(dryRun ? "check" : "remove", async () => {
      const { data } = await http.post<DbmsRetirement>(`${Monitoring.endpoint}/databases/${encodeURIComponent(dbmsId)}/retire`, { dry_run: dryRun }, { timeout: UPLOAD_TIMEOUT });
      return data;
    });
  }
}
