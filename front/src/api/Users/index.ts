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
import type { CourseUser, CourseUserInput, CourseUserQuery, JoinedRead, Page, PageQuery } from "~/types/api";

export class Users {
  static endpoint = "/catalog/users";

  static async list(query: CourseUserQuery = {}): Promise<Page<CourseUser>> {
    const { data } = await http.get<Page<CourseUser>>(Users.endpoint, { params: toQueryParams(query) });
    return data;
  }

  static async get(uid: string): Promise<CourseUser> {
    const { data } = await http.get<CourseUser>(`${Users.endpoint}/${encodeURIComponent(uid)}`);
    return data;
  }

  static async create(payload: CourseUserInput): Promise<CourseUser> {
    const { data } = await http.post<CourseUser>(Users.endpoint, payload);
    return data;
  }

  static async update(uid: string, payload: CourseUserInput): Promise<CourseUser> {
    const { data } = await http.put<CourseUser>(`${Users.endpoint}/${encodeURIComponent(uid)}`, payload);
    return data;
  }

  static async reads(uid: string, query: PageQuery = {}): Promise<Page<JoinedRead>> {
    const { data } = await http.get<Page<JoinedRead>>(`${Users.endpoint}/${encodeURIComponent(uid)}/reads`, { params: toQueryParams(query) });
    return data;
  }
}
