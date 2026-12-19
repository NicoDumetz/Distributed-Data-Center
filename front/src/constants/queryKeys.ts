// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : queryKeys.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import type { ArticleQuery, BeReadQuery, CourseUserQuery, Granularity, PageQuery, ReadQuery } from "~/types/api";

export const queryKeys = {
  readiness: ["health", "readiness"] as const,
  users: (query: CourseUserQuery) => ["users", "list", query] as const,
  user: (uid: string) => ["users", "detail", uid] as const,
  userReads: (uid: string, query: PageQuery) => ["users", "reads", uid, query] as const,
  articles: (query: ArticleQuery) => ["articles", "list", query] as const,
  article: (aid: string) => ["articles", "detail", aid] as const,
  articleContent: (aid: string, filename: string) => ["articles", "content", aid, filename] as const,
  reads: (query: ReadQuery) => ["reads", "list", query] as const,
  beRead: (query: BeReadQuery) => ["derived", "be-read", query] as const,
  popularRank: (granularity: Granularity) => ["derived", "popular-rank", granularity] as const,
  databases: ["monitoring", "databases"] as const,
  hdfs: ["monitoring", "hdfs"] as const,
  standby: ["monitoring", "standby"] as const,
  reconciliation: ["monitoring", "reconciliation"] as const,
  courseLoad: ["monitoring", "course-load"] as const,
  migration: ["migration", "interdc"] as const,
  accounts: (query: PageQuery) => ["accounts", "list", query] as const,
  clusterOverview: ["cluster", "overview"] as const,
  dataNodes: ["cluster", "datanodes"] as const,
  operation: (operationId: string) => ["cluster", "operation", operationId] as const,
};
