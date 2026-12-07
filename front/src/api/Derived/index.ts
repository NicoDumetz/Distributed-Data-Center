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
import { http, toQueryParams } from "~/helpers/Api";
import type { BeRead, BeReadQuery, BeReadRebuildResult, Granularity, Page, PopularRankRebuildResult, PopularRankResult } from "~/types/api";

export class Derived {
  static async beRead(query: BeReadQuery = {}): Promise<Page<BeRead>> {
    const { data } = await http.get<Page<BeRead>>("/be-read", { params: toQueryParams(query) });
    return data;
  }

  static async rebuildBeRead(): Promise<BeReadRebuildResult> {
    const { data } = await http.post<BeReadRebuildResult>("/admin/derived/be-read/rebuild", undefined, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async popularRank(granularity: Granularity): Promise<PopularRankResult> {
    const { data } = await http.get<PopularRankResult>(`/popular-rank/${granularity}`);
    return data;
  }

  static async rebuildPopularRank(): Promise<PopularRankRebuildResult> {
    const { data } = await http.post<PopularRankRebuildResult>("/admin/derived/popular-rank/rebuild", undefined, { timeout: UPLOAD_TIMEOUT });
    return data;
  }
}
