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

import { useEffect, useRef, useState } from "react";

interface VideoPlayerProps {
  url: string;
  filename: string;
  onUnsupported?: () => void;
}

export function VideoPlayer({ filename, onUnsupported, url }: VideoPlayerProps) {
  const video = useRef<HTMLVideoElement>(null);
  const [failed, setFailed] = useState(false);
  const isFlv = filename.toLowerCase().endsWith(".flv");

  useEffect(() => {
    setFailed(false);
    if (!isFlv || !video.current) {
      return;
    }
    let disposed = false;
    let destroy: (() => void) | null = null;
    void import("mpegts.js").then(({ default: mpegts }) => {
      if (disposed || !video.current) {
        return;
      }
      if (!mpegts.isSupported()) {
        setFailed(true);
        return;
      }
      const player = mpegts.createPlayer({ type: "flv", url, isLive: false }, { enableWorker: false });
      player.on(mpegts.Events.ERROR, () => setFailed(true));
      player.attachMediaElement(video.current);
      player.load();
      destroy = () => {
        player.pause();
        player.unload();
        player.detachMediaElement();
        player.destroy();
      };
    });
    return () => {
      disposed = true;
      destroy?.();
    };
  }, [isFlv, url]);

  useEffect(() => {
    if (failed) {
      onUnsupported?.();
    }
  }, [failed, onUnsupported]);

  if (failed) {
    return <div className="flex aspect-video items-center justify-center rounded-lg bg-slate-100 text-sm text-slate-500">This browser cannot decode {filename}. Download it to play it locally.</div>;
  }

  return <video ref={video} controls preload="metadata" src={isFlv ? undefined : url} onError={() => setFailed(true)} className="aspect-video w-full rounded-lg bg-slate-900" />;
}
