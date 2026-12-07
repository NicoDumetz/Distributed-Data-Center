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

import { MessageSquare, Share2, ThumbsUp } from "lucide-react";
import type { ReactNode } from "react";

function Flag({ on, icon, label }: { on: boolean; icon: ReactNode; label: string }) {
  return (
    <span title={`${label}: ${on ? "yes" : "no"}`} className={on ? "text-slate-700" : "text-slate-300"}>
      {icon}
    </span>
  );
}

export function InteractionFlags({ read }: { read: { aggreeOrNot: boolean; commentOrNot: boolean; shareOrNot: boolean } }) {
  return (
    <span className="inline-flex items-center gap-2">
      <Flag on={read.aggreeOrNot} label="Agreed" icon={<ThumbsUp className="h-3.5 w-3.5" />} />
      <Flag on={read.commentOrNot} label="Commented" icon={<MessageSquare className="h-3.5 w-3.5" />} />
      <Flag on={read.shareOrNot} label="Shared" icon={<Share2 className="h-3.5 w-3.5" />} />
    </span>
  );
}
