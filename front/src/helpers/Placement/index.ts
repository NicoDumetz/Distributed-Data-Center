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

import type { Category, Fragment, Granularity, Region } from "~/types/api";

export const FRAGMENTS: Fragment[] = ["dbms1", "dbms2"];

export const FRAGMENT_LABELS: Record<Fragment, string> = {
  dbms1: "DBMS1",
  dbms2: "DBMS2",
};

export const REGION_LABELS: Record<Region, string> = {
  Beijing: "Beijing",
  HongKong: "Hong Kong",
};

export function userFragment(region: Region | string): Fragment | null {
  if (region === "Beijing") {
    return "dbms1";
  }
  return region === "HongKong" ? "dbms2" : null;
}

export function articleFragments(category: Category | string): Fragment[] {
  if (category === "science") {
    return ["dbms1", "dbms2"];
  }
  return category === "technology" ? ["dbms2"] : [];
}

export function rankFragment(granularity: Granularity): Fragment {
  return granularity === "daily" ? "dbms1" : "dbms2";
}

export interface PlacementRule {
  table: string;
  key: string;
  dbms1: string;
  dbms2: string;
  replicated: string;
}

export const PLACEMENT_RULES: PlacementRule[] = [
  { table: "User", key: "region", dbms1: "Beijing", dbms2: "Hong Kong", replicated: "No" },
  { table: "Article", key: "category", dbms1: "science", dbms2: "science + technology", replicated: "science on both" },
  { table: "Read", key: "user region", dbms1: "reads of Beijing users", dbms2: "reads of Hong Kong users", replicated: "No" },
  { table: "Be-Read", key: "article category", dbms1: "science", dbms2: "science + technology", replicated: "science on both" },
  { table: "Popular-Rank", key: "granularity", dbms1: "daily", dbms2: "weekly + monthly", replicated: "No" },
];

export const TABLE_LABELS: Record<string, string> = {
  users: "User",
  articles: "Article",
  reads: "Read",
  be_read: "Be-Read",
  popular_rank: "Popular-Rank",
};

export function courseTimestamp(value: string | null | undefined): string {
  if (!value || !/^\d{13,14}$/.test(value)) {
    return "—";
  }
  return new Date(Number(value)).toLocaleString(undefined, { year: "numeric", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}
