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

import { http } from "~/helpers/Api";
import type { Migration as MigrationState } from "~/types/api";

export class Migration {
  static endpoint = "/admin/migrations/interdc";

  static async current(): Promise<MigrationState | null> {
    const { data, status } = await http.get<MigrationState>(Migration.endpoint, { validateStatus: (code) => code === 200 || code === 404, trackActivity: false });
    return status === 404 ? null : data;
  }

  static async start(): Promise<MigrationState> {
    const { data } = await http.post<MigrationState>(Migration.endpoint);
    return data;
  }
}
