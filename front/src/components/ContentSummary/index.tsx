// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { FileText, Film, Image as ImageIcon } from "lucide-react";

import type { Article } from "~/types/api";

export function ContentSummary({ article }: { article: Article }) {
  const images = article.image?.length ?? 0;
  return (
    <span className="inline-flex items-center gap-3 text-xs text-slate-500">
      <span className={article.text ? "inline-flex items-center gap-1" : "inline-flex items-center gap-1 text-slate-300"} title="Text">
        <FileText className="h-3.5 w-3.5" />
      </span>
      <span className={images > 0 ? "inline-flex items-center gap-1" : "inline-flex items-center gap-1 text-slate-300"} title={`${images} image${images === 1 ? "" : "s"}`}>
        <ImageIcon className="h-3.5 w-3.5" />
        {images}
      </span>
      <span className={article.video ? "inline-flex items-center gap-1 text-slate-700" : "inline-flex items-center gap-1 text-slate-300"} title={article.video ? "Video" : "No video"}>
        <Film className="h-3.5 w-3.5" />
      </span>
    </span>
  );
}
