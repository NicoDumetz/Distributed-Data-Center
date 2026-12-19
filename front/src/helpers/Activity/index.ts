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
import type { Article, ClusterOperation, ContentUploadResponse, Dbms3Action, CourseUser, Fragment, Granularity, Read } from "~/types/api";

export type ActivityResource = "user" | "article" | "read" | "be-read" | "rank";

export type ActivityEvent =
  | { id: string; at: number; kind: "dbms3"; label: string; requestId: string; action: Dbms3Action; phase: "start" | "done" | "error"; durationMs: number }
  | { id: string; at: number; kind: "metadata"; fromApi?: boolean; method: string; resource: ActivityResource; label: string; fragments: Fragment[]; durationMs: number }
  | { id: string; at: number; kind: "store"; fromApi?: boolean; label: string; files: number; bytes: number; fragments: Fragment[]; durationMs: number }
  | { id: string; at: number; kind: "read"; fromApi?: boolean; label: string; files: number; durationMs: number }
  | { id: string; at: number; kind: "cluster"; label: string; nodeId: string | null; requestId: string; phase: "start" | "accepted" | "error"; result?: ClusterOperation; durationMs: number }
  | { id: string; at: number; kind: "waiting"; label: string; requestId: string; phase: "start" | "done" | "error"; durationMs: number }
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
    activityRequest?: { id: string; label: string; nodeId: string | null; cluster: boolean; timer?: number; visible: boolean };
  }
}

const CHANNEL_NAME = "ddbs-console-activity";
const READ_COALESCE_WINDOW = 600;

const listeners = new Set<ActivityListener>();
const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(CHANNEL_NAME);
let sequence = 0;
let pendingRead: { fromApi: boolean; files: number; startedAt: number; timer: number } | null = null;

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

function queueRead(startedAt: number, fromApi: boolean): void {
  if (pendingRead) {
    pendingRead.files += 1;
    pendingRead.fromApi ||= fromApi;
    return;
  }
  pendingRead = {
    fromApi,
    files: 1,
    startedAt,
    timer: window.setTimeout(() => {
      if (!pendingRead) {
        return;
      }
      const { files, startedAt: firstStartedAt, fromApi: continued } = pendingRead;
      pendingRead = null;
      emitActivity({ kind: "read", fromApi: continued, label: `Read ${files} article file${files === 1 ? "" : "s"} from HDFS`, files, durationMs: Date.now() - firstStartedAt });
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
  const fromApi = !!config.activityRequest?.visible;

  if (root === "catalog" && rest[0] === "users") {
    const uid = rest[1];
    if (uid && rest[2] === "reads") {
      emitActivity({ kind: "metadata", fromApi, method, resource: "read", label: `Join reads of user ${uid} with articles`, fragments: FRAGMENTS, durationMs });
      return;
    }
    if (uid || method !== "get") {
      const user = response.data as CourseUser;
      const fragment = userFragment(user.region);
      emitActivity({ kind: "metadata", fromApi, method, resource: "user", label: `${verb(method)} user ${user.uid} · ${user.region}`, fragments: fragment ? [fragment] : FRAGMENTS, durationMs });
      return;
    }
    const region = param(config, "region");
    const fragment = region ? userFragment(region) : null;
    const fragments = fragment ? [fragment] : FRAGMENTS;
    emitActivity({ kind: "metadata", fromApi, method, resource: "user", label: `List users${region ? ` in ${region}` : ""}${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "articles") {
    const aid = rest[0];
    if (aid && rest[1] === "contents") {
      if (method === "post") {
        const result = response.data as ContentUploadResponse;
        emitActivity({ kind: "store", fromApi, label: `Store ${result.content_type} ${result.filename} in HDFS`, files: 1, bytes: config.uploadBytes ?? 0, fragments: await categoryFragments(http, aid), durationMs });
      } else {
        queueRead(config.startedAt ?? Date.now(), fromApi);
      }
      return;
    }
    if (aid || method !== "get") {
      const article = response.data as Article;
      const fragments = method === "get" ? articleFragments(article.category).slice(0, 1) : articleFragments(article.category);
      const replicated = method !== "get" && fragments.length > 1 ? " (replicated)" : "";
      emitActivity({ kind: "metadata", fromApi, method, resource: "article", label: `${verb(method)} ${article.category} article ${article.aid}${replicated}`, fragments, durationMs });
      return;
    }
    const category = param(config, "category");
    const fragments = category ? articleFragments(category).slice(0, 1) : FRAGMENTS;
    emitActivity({ kind: "metadata", fromApi, method, resource: "article", label: `List ${category ?? "all"} articles${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "reads") {
    if (method === "post") {
      const read = response.data as Read;
      emitActivity({ kind: "metadata", fromApi, method, resource: "read", label: `Insert read of article ${read.aid} by user ${read.uid}`, fragments: await regionFragments(http, read.uid), durationMs });
      return;
    }
    const uid = param(config, "uid");
    const fragments = uid ? await regionFragments(http, uid) : FRAGMENTS;
    emitActivity({ kind: "metadata", fromApi, method, resource: "read", label: `List reads${uid ? ` of user ${uid}` : ""}${listScope(fragments)}`, fragments, durationMs });
    return;
  }

  if (root === "be-read") {
    const aid = param(config, "aid");
    const fragments = aid ? (await categoryFragments(http, aid)).slice(0, 1) : FRAGMENTS;
    emitActivity({ kind: "metadata", fromApi, method, resource: "be-read", label: aid ? `Be-Read of article ${aid}` : "List Be-Read (fan-out)", fragments, durationMs });
    return;
  }

  if (root === "popular-rank" && rest[0]) {
    const granularity = rest[0] as Granularity;
    emitActivity({ kind: "metadata", fromApi, method, resource: "rank", label: `Top 5 ${granularity}`, fragments: [rankFragment(granularity)], durationMs });
    return;
  }

  if (root === "admin" && rest[0] === "derived") {
    const target = rest[1] === "be-read" ? "Be-Read" : "Popular-Rank";
    emitActivity({ kind: "metadata", fromApi, method, resource: rest[1] === "be-read" ? "be-read" : "rank", label: `Rebuild ${target} from every Read fragment`, fragments: FRAGMENTS, durationMs });
  }
}

function startRequest(config: InternalAxiosRequestConfig) {
  const path = (config.url ?? "").split("?")[0];
  const cluster = config.method === "post" && path.match(/^\/admin\/cluster\/datanodes(?:\/([^/]+)\/(decommission|recommission))?$/);
  if (!cluster && !/^\/(catalog\/users|articles|reads|popular-rank|be-read|admin\/derived)(\/|$)/.test(path)) return;

  const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  if (cluster) {
    const nodeId = cluster[1] ?? null;
    const label = nodeId ? `${cluster[2] === "decommission" ? "Decommission" : "Recommission"} ${nodeId}` : "Add a DataNode";
    config.activityRequest = { id, label, nodeId, cluster: true, visible: true };
    emitActivity({ kind: "cluster", phase: "start", requestId: id, label, nodeId, durationMs: 0 });
    return;
  }

  const [, root, resource] = path.split("/");
  const label = root === "admin" ? "Rebuild derived data" : `${verb(config.method ?? "get")} ${root === "catalog" ? resource : root}`;
  const request: NonNullable<InternalAxiosRequestConfig["activityRequest"]> = { id, label, nodeId: null, cluster: false, visible: false };
  config.activityRequest = request;
  request.timer = window.setTimeout(() => {
    request.visible = true;
    emitActivity({ kind: "waiting", phase: "start", requestId: id, label, durationMs: 0 });
  }, 600);
}

function finishRequest(config: InternalAxiosRequestConfig | undefined, response?: AxiosResponse) {
  const request = config?.activityRequest;
  if (!request) return;
  window.clearTimeout(request.timer);
  if (!request.visible) return;
  const common = { requestId: request.id, label: request.label, durationMs: Date.now() - (config.startedAt ?? Date.now()) };
  if (request.cluster) {
    emitActivity({ ...common, kind: "cluster", phase: response ? "accepted" : "error", nodeId: request.nodeId, result: response?.data });
  } else {
    emitActivity({ ...common, kind: "waiting", phase: response ? "done" : "error" });
  }
}

export function installActivityTracking(http: AxiosInstance): void {
  http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    config.startedAt = Date.now();
    if (config.trackActivity !== false) startRequest(config);
    if (config.data instanceof FormData) {
      const file = config.data.get("file");
      config.uploadBytes = file instanceof File ? file.size : 0;
    }
    return config;
  });
  http.interceptors.response.use((response) => {
    if (response.config.trackActivity !== false) {
      finishRequest(response.config, response);
      void describe(http, response);
    }
    return response;
  }, (error) => {
    finishRequest(error.config);
    return Promise.reject(error);
  });
}
