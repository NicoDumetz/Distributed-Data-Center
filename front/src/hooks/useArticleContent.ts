// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : useArticleContent.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo } from "react";

import { Articles } from "~/api";
import { queryKeys } from "~/constants/queryKeys";

export function useArticleBlob(aid: string, filename: string | null | undefined, enabled = true) {
  return useQuery({
    queryKey: queryKeys.articleContent(aid, filename ?? ""),
    queryFn: () => Articles.content(aid, filename as string),
    enabled: enabled && Boolean(filename),
    staleTime: Infinity,
    gcTime: 5 * 60 * 1000,
  });
}

export function useObjectUrl(blob: Blob | undefined, type?: string): string | null {
  const url = useMemo(() => (blob ? URL.createObjectURL(type ? new Blob([blob], { type }) : blob) : null), [blob, type]);
  useEffect(
    () => () => {
      if (url) {
        URL.revokeObjectURL(url);
      }
    },
    [url],
  );
  return url;
}

export function useArticleText(aid: string, filename: string | null | undefined) {
  const blob = useArticleBlob(aid, filename);
  return useQuery({
    queryKey: [...queryKeys.articleContent(aid, filename ?? ""), "text"],
    queryFn: () => (blob.data as Blob).text(),
    enabled: blob.isSuccess,
    staleTime: Infinity,
  });
}
