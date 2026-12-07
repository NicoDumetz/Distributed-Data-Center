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
import type { Account, AccountCreate, AccountUpdate, Page, PageQuery } from "~/types/api";

export class Accounts {
  static endpoint = "/accounts";

  static async list(query: PageQuery = {}): Promise<Page<Account>> {
    const { data } = await http.get<Page<Account>>(Accounts.endpoint, { params: toQueryParams(query) });
    return data;
  }

  static async create(payload: AccountCreate): Promise<Account> {
    const { data } = await http.post<Account>(Accounts.endpoint, payload);
    return data;
  }

  static async update(username: string, payload: AccountUpdate): Promise<Account> {
    const { data } = await http.put<Account>(`${Accounts.endpoint}/${encodeURIComponent(username)}`, payload);
    return data;
  }

  static async remove(username: string): Promise<void> {
    await http.delete(`${Accounts.endpoint}/${encodeURIComponent(username)}`);
  }
}
