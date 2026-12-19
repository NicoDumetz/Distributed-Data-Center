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
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { http } from "~/helpers/Api";
import type { ClusterOperation, ClusterOverview, DataNodeList } from "~/types/api";

export class Cluster {
  static endpoint = "/admin/cluster";

  static async overview(): Promise<ClusterOverview> {
    const { data } = await http.get<ClusterOverview>(`${Cluster.endpoint}/overview`);
    return data;
  }

  static async dataNodes(): Promise<DataNodeList> {
    const { data } = await http.get<DataNodeList>(`${Cluster.endpoint}/datanodes`);
    return data;
  }

  static async topology(): Promise<DataNodeList> {
    const { data } = await http.get<DataNodeList>(`${Cluster.endpoint}/datanodes`, { params: { details: false } });
    return data;
  }

  static async refreshDataNodes(): Promise<DataNodeList> {
    const { data } = await http.post<DataNodeList>(`${Cluster.endpoint}/datanodes/refresh`);
    return data;
  }

  static async addDataNode(): Promise<ClusterOperation> {
    const { data } = await http.post<ClusterOperation>(`${Cluster.endpoint}/datanodes`);
    return data;
  }

  static async decommission(nodeId: string): Promise<ClusterOperation> {
    const { data } = await http.post<ClusterOperation>(`${Cluster.endpoint}/datanodes/${encodeURIComponent(nodeId)}/decommission`);
    return data;
  }

  static async recommission(nodeId: string): Promise<ClusterOperation> {
    const { data } = await http.post<ClusterOperation>(`${Cluster.endpoint}/datanodes/${encodeURIComponent(nodeId)}/recommission`);
    return data;
  }

  static async operation(operationId: string): Promise<ClusterOperation> {
    const { data } = await http.get<ClusterOperation>(`${Cluster.endpoint}/operations/${encodeURIComponent(operationId)}`);
    return data;
  }
}
