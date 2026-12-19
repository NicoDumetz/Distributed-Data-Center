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
import { http } from "~/helpers/Api";
import type { BulkLoadStatus, DatabaseMonitoring, DbmsExpansion, DbmsRetirement, Fragment, HdfsMonitoring, ReconciliationReport, StandbyPromotion, StandbyStatus } from "~/types/api";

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

  static async expand(): Promise<DbmsExpansion> {
    const { data } = await http.post<DbmsExpansion>(`${Monitoring.endpoint}/databases/expand`, undefined, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async retire(dbmsId: string, dryRun: boolean): Promise<DbmsRetirement> {
    const { data } = await http.post<DbmsRetirement>(`${Monitoring.endpoint}/databases/${encodeURIComponent(dbmsId)}/retire`, { dry_run: dryRun }, { timeout: UPLOAD_TIMEOUT });
    return data;
  }
}
