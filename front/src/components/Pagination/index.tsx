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
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "~/components/Button";
import { MAX_PAGE_OFFSET } from "~/constants/app";
import { formatNumber } from "~/helpers/Format";

interface PaginationProps {
  offset: number;
  limit: number;
  total: number;
  onChange: (offset: number) => void;
}

export function Pagination({ limit, offset, onChange, total }: PaginationProps) {
  const start = total === 0 ? 0 : offset + 1;
  const end = Math.min(offset + limit, total);
  const canGoBack = offset > 0;
  const canGoForward = offset + limit < total && offset + limit <= MAX_PAGE_OFFSET;

  return (
    <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
      <span>
        Showing <span className="font-medium text-slate-700">{formatNumber(start)}</span>–<span className="font-medium text-slate-700">{formatNumber(end)}</span> of{" "}
        <span className="font-medium text-slate-700">{formatNumber(total)}</span>
      </span>
      <div className="flex gap-1.5">
        <Button variant="secondary" size="sm" icon={<ChevronLeft className="h-4 w-4" />} disabled={!canGoBack} onClick={() => onChange(Math.max(offset - limit, 0))}>
          Previous
        </Button>
        <Button variant="secondary" size="sm" disabled={!canGoForward} onClick={() => onChange(offset + limit)}>
          Next
          <ChevronRight className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
