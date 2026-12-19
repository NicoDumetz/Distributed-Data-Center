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
import type { Article, ArticleInput, ArticleQuery, ContentType, ContentUploadResponse, Page } from "~/types/api";

export class Articles {
  static endpoint = "/articles";

  static async list(query: ArticleQuery = {}): Promise<Page<Article>> {
    const { data } = await http.get<Page<Article>>(Articles.endpoint, { params: toQueryParams(query) });
    return data;
  }

  static async get(aid: string): Promise<Article> {
    const { data } = await http.get<Article>(`${Articles.endpoint}/${encodeURIComponent(aid)}`);
    return data;
  }

  static async create(payload: ArticleInput): Promise<Article> {
    const { data } = await http.post<Article>(Articles.endpoint, payload);
    return data;
  }

  static async update(aid: string, payload: ArticleInput & { aid: string }): Promise<Article> {
    const { data } = await http.put<Article>(`${Articles.endpoint}/${encodeURIComponent(aid)}`, payload);
    return data;
  }

  static async upload(aid: string, type: ContentType, file: File): Promise<ContentUploadResponse> {
    const body = new FormData();
    body.append("file", file);
    const { data } = await http.post<ContentUploadResponse>(`${Articles.endpoint}/${encodeURIComponent(aid)}/contents/${type}`, body, { timeout: UPLOAD_TIMEOUT });
    return data;
  }

  static async content(aid: string, filename: string): Promise<Blob> {
    const { data } = await http.get<Blob>(`${Articles.endpoint}/${encodeURIComponent(aid)}/contents/${encodeURIComponent(filename)}`, { responseType: "blob", timeout: UPLOAD_TIMEOUT });
    return data;
  }
}
