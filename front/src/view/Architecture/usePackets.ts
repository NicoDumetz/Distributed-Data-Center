// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : usePackets.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { useCallback, useEffect, useRef, useState } from "react";

export type Point = readonly [number, number];

export interface Packet {
  id: number;
  route: Point[];
  color: string;
  start: number;
  duration: number;
}

export interface PacketPosition {
  id: number;
  x: number;
  y: number;
  color: string;
}

export interface SendOptions {
  delay?: number;
  duration?: number;
}

const DEFAULT_DURATION = 900;

function ease(progress: number): number {
  return progress < 0.5 ? 2 * progress * progress : 1 - (-2 * progress + 2) ** 2 / 2;
}

function pointAlong(route: Point[], progress: number): Point {
  const lengths = route.slice(1).map((point, index) => Math.hypot(point[0] - route[index][0], point[1] - route[index][1]));
  const total = lengths.reduce((sum, length) => sum + length, 0);
  let remaining = total * progress;
  for (let index = 0; index < lengths.length; index += 1) {
    if (remaining <= lengths[index] || index === lengths.length - 1) {
      const ratio = lengths[index] === 0 ? 1 : Math.min(remaining / lengths[index], 1);
      const [fromX, fromY] = route[index];
      const [toX, toY] = route[index + 1];
      return [fromX + (toX - fromX) * ratio, fromY + (toY - fromY) * ratio];
    }
    remaining -= lengths[index];
  }
  return route[route.length - 1];
}

export function usePackets() {
  const packets = useRef<Packet[]>([]);
  const highlights = useRef(new Map<string, { color: string; until: number }>());
  const frame = useRef<number | null>(null);
  const sequence = useRef(0);
  const [now, setNow] = useState(() => performance.now());

  const tick = useCallback(() => {
    const current = performance.now();
    packets.current = packets.current.filter((packet) => current < packet.start + packet.duration);
    highlights.current.forEach((value, key) => {
      if (value.until < current) {
        highlights.current.delete(key);
      }
    });
    setNow(current);
    frame.current = packets.current.length > 0 || highlights.current.size > 0 ? requestAnimationFrame(tick) : null;
  }, []);

  const wake = useCallback(() => {
    if (frame.current === null) {
      frame.current = requestAnimationFrame(tick);
    }
  }, [tick]);

  useEffect(
    () => () => {
      if (frame.current !== null) {
        cancelAnimationFrame(frame.current);
      }
    },
    [],
  );

  const send = useCallback(
    (route: Point[], color: string, options: SendOptions = {}) => {
      sequence.current += 1;
      const duration = options.duration ?? DEFAULT_DURATION;
      const start = performance.now() + (options.delay ?? 0);
      packets.current.push({ id: sequence.current, route, color, start, duration });
      wake();
      return (options.delay ?? 0) + duration;
    },
    [wake],
  );

  const highlight = useCallback(
    (key: string, color: string, delay = 0, length = 900) => {
      window.setTimeout(() => {
        highlights.current.set(key, { color, until: performance.now() + length });
        wake();
      }, delay);
    },
    [wake],
  );

  const positions: PacketPosition[] = packets.current
    .filter((packet) => now >= packet.start)
    .map((packet) => {
      const [x, y] = pointAlong(packet.route, ease(Math.min((now - packet.start) / packet.duration, 1)));
      return { id: packet.id, x, y, color: packet.color };
    });

  const highlighted = (key: string): string | null => highlights.current.get(key)?.color ?? null;

  return { positions, send, highlight, highlighted };
}
