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

import { http, toQueryParams } from "~/helpers/Api";
import type { Page, Read, ReadInput, ReadQuery } from "~/types/api";

export class Reads {
  static endpoint = "/reads";

  static async list(query: ReadQuery = {}): Promise<Page<Read>> {
    const { data } = await http.get<Page<Read>>(Reads.endpoint, { params: toQueryParams(query) });
    return data;
  }

  static async create(payload: ReadInput): Promise<Read> {
    const { data } = await http.post<Read>(Reads.endpoint, payload);
    return data;
  }

  static async update(uid: string, readId: string, payload: ReadInput): Promise<Read> {
    const { data } = await http.put<Read>(`/catalog/users/${encodeURIComponent(uid)}/reads/${encodeURIComponent(readId)}`, payload);
    return data;
  }
}
