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

import type { AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from "axios";

import { FRAGMENTS, articleFragments, rankFragment, userFragment } from "~/helpers/Placement";
import type { Article, ContentUploadResponse, CourseUser, Fragment, Granularity, Read } from "~/types/api";

export type ActivityResource = "user" | "article" | "read" | "be-read" | "rank";

export type ActivityEvent =
  | { id: string; at: number; kind: "metadata"; method: string; resource: ActivityResource; label: string; fragments: Fragment[]; durationMs: number }
  | { id: string; at: number; kind: "store"; label: string; files: number; bytes: number; fragments: Fragment[]; durationMs: number }
  | { id: string; at: number; kind: "read"; label: string; files: number; durationMs: number }
  | { id: string; at: number; kind: "cluster"; label: string; nodeId: string | null; operation: string; durationMs: number }
  | { id: string; at: number; kind: "replica"; label: string; nodes: string[]; durationMs: number };

export type ActivityEventInput = ActivityEvent extends infer Event ? (Event extends ActivityEvent ? Omit<Event, "id" | "at"> : never) : never;

type ActivityListener = (event: ActivityEvent) => void;

declare module "axios" {
  interface AxiosRequestConfig {
    trackActivity?: boolean;
  }
  interface InternalAxiosRequestConfig {
    startedAt?: number;
    uploadBytes?: number;
  }
}

const CHANNEL_NAME = "ddbs-console-activity";
const READ_COALESCE_WINDOW = 600;

const listeners = new Set<ActivityListener>();
const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(CHANNEL_NAME);
let sequence = 0;
let pendingRead: { files: number; startedAt: number; timer: number } | null = null;

channel?.addEventListener("message", (message: MessageEvent<ActivityEvent>) => {
  listeners.forEach((listener) => listener(message.data));
});

export function emitActivity(input: ActivityEventInput): void {
  sequence += 1;
  const event = { ...input, id: `${Date.now()}-${sequence}-${Math.random().toString(36).slice(2, 8)}`, at: Date.now() } as ActivityEvent;
  listeners.forEach((listener) => listener(event));
  channel?.postMessage(event);
}

export function subscribeActivity(listener: ActivityListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function verb(method: string): string {
  switch (method) {
    case "post":
      return "Insert";
    case "put":
      return "Update";
    case "delete":
      return "Delete";
    default:
      return "Read";
  }
}

function param(config: InternalAxiosRequestConfig, name: string): string | null {
  const params = config.params as Record<string, unknown> | undefined;
  const value = params?.[name];
  return typeof value === "string" && value !== "" ? value : null;
}

function queueRead(startedAt: number): void {
  if (pendingRead) {
    pendingRead.files += 1;
    return;
  }
  pendingRead = {
    files: 1,
    startedAt,
    timer: window.setTimeout(() => {
      if (!pendingRead) {
        return;
      }
      const { files, startedAt: firstStartedAt } = pendingRead;
      pendingRead = null;
      emitActivity({ kind: "read", label: `Read ${files} article file${files === 1 ? "" : "s"} from HDFS`, files, durationMs: Date.now() - firstStartedAt });
    }, READ_COALESCE_WINDOW),
  };
}

async function regionFragments(http: AxiosInstance, uid: string): Promise<Fragment[]> {
  try {
    const { data } = await http.get<CourseUser>(`/catalog/users/${encodeURIComponent(uid)}`, { trackActivity: false });
    const fragment = userFragment(data.region);
    return fragment ? [fragment] : FRAGMENTS;
  } catch {
    return FRAGMENTS;
  }
}

async function categoryFragments(http: AxiosInstance, aid: string): Promise<Fragment[]> {
  try {
    const { data } = await http.get<Article>(`/articles/${encodeURIComponent(aid)}`, { trackActivity: false });
    return articleFragments(data.category);
  } catch {
    return FRAGMENTS;
  }
}

function listScope(fragments: Fragment[]): string {
  return fragments.length > 1 ? " (fan-out)" : "";
}

async function describe(http: AxiosInstance, response: AxiosResponse): Promise<void> {
  const config = response.config;
  const method = (config.method ?? "get").toLowerCase();
  const path = (config.url ?? "").split("?")[0];
  const segments = path.split("/").filter(Boolean).map(decodeURIComponent);
  const durationMs = Date.now() - (config.startedAt ?? Date.now());
  const [root, ...rest] = segments;

  if (root === "catalog" && rest[0] === "users") {
    const uid = rest[1];
    if (uid && rest[2] === "reads") {
      emitActivity({ kind: "metadata", method, resource: "read", label: `Join reads of user ${uid} with articles`, fragments: FRAGMENTS, durationMs });
      return;
    }
    if (uid || method !== "get") {
      const user = response.data as CourseUser;
      const fragment = userFragment(user.region);
      emitActivity({ kind: "metadata", method, resource: "user", label: `${verb(method)} user ${user.uid} · ${user.region}`, fragments: fragment ? [fragment] : FRAGMENTS, durationMs });
      return;
    }
    const region = param(config, "region");
    const fragment = region ? userFragment(region) : null;
    const fragments = fragment ? [fragment] : FRAGMENTS;
    emitActivity({ kind: "metadata", method, resource: "user", label: `List users${region ? ` in ${region}` : ""}${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "articles") {
    const aid = rest[0];
    if (aid && rest[1] === "contents") {
      if (method === "post") {
        const result = response.data as ContentUploadResponse;
        emitActivity({ kind: "store", label: `Store ${result.content_type} ${result.filename} in HDFS`, files: 1, bytes: config.uploadBytes ?? 0, fragments: await categoryFragments(http, aid), durationMs });
      } else {
        queueRead(config.startedAt ?? Date.now());
      }
      return;
    }
    if (aid || method !== "get") {
      const article = response.data as Article;
      const fragments = method === "get" ? articleFragments(article.category).slice(0, 1) : articleFragments(article.category);
      const replicated = method !== "get" && fragments.length > 1 ? " (replicated)" : "";
      emitActivity({ kind: "metadata", method, resource: "article", label: `${verb(method)} ${article.category} article ${article.aid}${replicated}`, fragments, durationMs });
      return;
    }
    const category = param(config, "category");
    const fragments = category ? articleFragments(category).slice(0, 1) : FRAGMENTS;
    emitActivity({ kind: "metadata", method, resource: "article", label: `List ${category ?? "all"} articles${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "reads") {
    if (method === "post") {
      const read = response.data as Read;
      emitActivity({ kind: "metadata", method, resource: "read", label: `Insert read of article ${read.aid} by user ${read.uid}`, fragments: await regionFragments(http, read.uid), durationMs });
      return;
    }
    const uid = param(config, "uid");
    const fragments = uid ? await regionFragments(http, uid) : FRAGMENTS;
    emitActivity({ kind: "metadata", method, resource: "read", label: `List reads${uid ? ` of user ${uid}` : ""}${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "be-read") {
    const aid = param(config, "aid");
    const fragments = aid ? (await categoryFragments(http, aid)).slice(0, 1) : FRAGMENTS;
    emitActivity({ kind: "metadata", method, resource: "be-read", label: aid ? `Be-Read of article ${aid}` : "List Be-Read (fan-out)", fragments, durationMs });
    return;
  }

  if (root === "popular-rank" && rest[0]) {
    const granularity = rest[0] as Granularity;
    emitActivity({ kind: "metadata", method, resource: "rank", label: `Top 5 ${granularity}`, fragments: [rankFragment(granularity)], durationMs });
    return;
  }

  if (root === "admin" && rest[0] === "derived") {
    const target = rest[1] === "be-read" ? "Be-Read" : "Popular-Rank";
    emitActivity({ kind: "metadata", method, resource: rest[1] === "be-read" ? "be-read" : "rank", label: `Rebuild ${target} from every Read fragment`, fragments: FRAGMENTS, durationMs });
    return;
  }

  if (root === "admin" && rest[0] === "cluster" && rest[1] === "datanodes" && method === "post") {
    if (rest.length === 2) {
      emitActivity({ kind: "cluster", label: "Add a DataNode", nodeId: null, operation: "add", durationMs });
    } else if (rest.length === 4) {
      emitActivity({ kind: "cluster", label: `${rest[3] === "decommission" ? "Decommission" : "Recommission"} ${rest[2]}`, nodeId: rest[2], operation: rest[3], durationMs });
    }
  }
}

export function installActivityTracking(http: AxiosInstance): void {
  http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    config.startedAt = Date.now();
    if (config.data instanceof FormData) {
      const file = config.data.get("file");
      config.uploadBytes = file instanceof File ? file.size : 0;
    }
    return config;
  });
  http.interceptors.response.use((response) => {
    if (response.config.trackActivity !== false) {
      void describe(http, response);
    }
    return response;
  });
}
